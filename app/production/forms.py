from django import forms

from costs import holding_rate
from economics import direct, net_b2c


DEFAULT_RATES = {
    "cost": direct,
    "holding": tuple(round(x * holding_rate, 6) for x in direct),
    "penalty": net_b2c,
}


def with_rates(values, problem=None):
    """Переносим ставки из снимка модели в старых расчётах без этих полей."""
    if not isinstance(values, dict):
        raise ValueError
    keys = {f"{name}_{code}" for name in DEFAULT_RATES for code in "ab"}
    if keys.intersection(values):
        return values.copy()
    rates = DEFAULT_RATES if problem is None else problem
    if not isinstance(rates, dict):
        raise ValueError
    result = values.copy()
    for name in DEFAULT_RATES:
        pair = rates[name]
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError
        for code, value in zip("ab", pair):
            result[f"{name}_{code}"] = value
    return result


def rate(label, name, index):
    return forms.FloatField(label=label, initial=DEFAULT_RATES[name][index],
                            min_value=0, max_value=1_000_000_000)



def quantity(label, default, step=1, maximum=1000000):
    return forms.IntegerField(
        label=label, min_value=0, max_value=maximum, initial=default, step_size=step
    )


class PlanForm(forms.Form):
    horizon = forms.IntegerField(label="Недель", min_value=1, max_value=12, initial=12)
    mode = forms.ChoiceField(
        initial="compare",
        label="Критерии",
        choices=[
            ("compare", "Ожидание и гарантия"),
            ("all", "Также рассчитать минимакс"),
        ],
    )
    peak = forms.ChoiceField(
        initial="last",
        label="Когда возможен пик",
        choices=[
            ("last", "Только в последнюю неделю"),
            ("always", "Каждую неделю"),
        ],
    )
    path = forms.ChoiceField(
        initial="late",
        label="Показать ход производства",
        choices=[
            ("late", "Средний спрос, в конце пик"),
            ("middle", "Всегда средний"),
            ("low", "Всегда низкий"),
            ("max", "Максимум каждую неделю"),
        ],
    )
    stock_a = quantity("Остаток A1", 0, 100, 2000)
    stock_b = quantity("Остаток B1", 0, 50, 1000)
    contract_a = quantity("Договоры A1", 2000, 100, 6000)
    contract_b = quantity("Договоры B1", 1000, 50, 3000)
    low_a = quantity("Низкий A1", 1000, 100, 5000)
    low_b = quantity("Низкий B1", 300, 50, 2000)
    mid_a = quantity("Средний A1", 2000, 100, 5000)
    mid_b = quantity("Средний B1", 600, 50, 2000)
    high_a = quantity("Пик A1", 3000, 100, 5000)
    high_b = quantity("Пик B1", 900, 50, 2000)
    low_pct = forms.IntegerField(
        label="Низкий, %", initial=20, min_value=1, max_value=98
    )
    high_pct = forms.IntegerField(label="Пик, %", initial=20, min_value=1, max_value=98)
    cost_a = rate("Выпуск лампочки, ₽", "cost", 0)
    cost_b = rate("Выпуск светильника, ₽", "cost", 1)
    holding_a = rate("Хранение лампочки, ₽/нед.", "holding", 0)
    holding_b = rate("Хранение светильника, ₽/нед.", "holding", 1)
    penalty_a = rate("Потерянная продажа лампочки, ₽", "penalty", 0)
    penalty_b = rate("Потерянная продажа светильника, ₽", "penalty", 1)

    lead = quantity("Срок поставки, недель", 4, maximum=12)
    modules = quantity("Модули B1 на складе", 30000)
    reserve = quantity("Страховой запас модулей", 500)
    arrivals = forms.CharField(
        label="Поступления по неделям",
        required=False,
        help_text="Через запятую. Пропущенные в конце недели считаются нулевыми.",
    )

    def clean_arrivals(self):
        raw = self.cleaned_data["arrivals"]
        if not raw:
            return []
        parts = [v.strip() for v in raw.split(",")]
        if len(parts) > 12 or any(not v.isdecimal() or len(v) > 7 for v in parts):
            raise forms.ValidationError("Введите до 12 целых неотрицательных чисел.")
        return list(map(int, parts))

    def clean(self):
        d = super().clean()
        if self.errors:
            return d
        if d["low_pct"] + d["high_pct"] >= 100:
            self.add_error("high_pct", "Для среднего спроса нужен хотя бы 1%.")
        for code in ("a", "b"):
            if not d["low_" + code] <= d["mid_" + code] <= d["high_" + code]:
                self.add_error(
                    "mid_" + code, "Средний спрос должен быть между низким и пиковым."
                )
        if len(d["arrivals"]) > d["horizon"]:
            self.add_error("arrivals", "Слишком много недель для выбранного горизонта.")
        return d
