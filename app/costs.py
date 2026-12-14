"""Учебная калькуляция. Запуск из корня проекта: python3 app/costs.py"""
from math import isclose

# A1 и B1. В строке указаны количество и цена одной единицы с доставкой.
materials = [
    ("Плата A1 / блок B1 с управлением", 1, 180, 1, 630),
    ("Светодиодный модуль", 1, 55, 4, 115),
    ("Колба / панель", 1, 24, 1, 240),
    ("Цоколь / клеммы и крепёж", 1, 16, 1, 95),
    ("Упаковка", 1, 15, 1, 75),
    ("Пластик, кг / листовой металл, кг", .06, 350, .9, 160),
]
# Подразделение, штат, среднемесячный оклад до удержаний, руб.
staff = [
    ("Изготовление корпусов", 20, 95000),
    ("Сборка и упаковка", 36, 80000),
    ("Технический контроль", 10, 85000),
    ("Склад", 10, 75000),
    ("Обслуживание оборудования", 6, 105000),
    ("Инженерный отдел", 7, 140000),
    ("Закупки и логистика", 6, 110000),
    ("Продажи", 8, 105000),
    ("Руководство", 3, 210000),
    ("Бухгалтерия и финансы", 4, 110000),
    ("Кадры", 2, 90000),
    ("ИТ", 3, 150000),
    ("Вспомогательные службы", 5, 65000),
]
volume = (4000, 1600)
equipment = (27, 105)
labor = (9.8, 28)  # человеко-минуты
area = {"Цех": 1500, "Склад": 600, "Офис и бытовые помещения": 300}
rent_rate = 900  # руб./м² в месяц
weeks = 52 / 12
pay_factor = 1.30  # условный коэффициент расходов работодателя
holding_rate = .003  # за неделю
input_weeks = 2
finished_weeks = .5
# Условные паллето-места, занятые сырьём, деталями и готовой продукцией.
places = (40, 100)


def total(pair):
    return sum(x * y for x, y in zip(pair, volume))


def calculate():
    assert sum(n for _, n, _ in staff) == 120
    payroll = sum(n * salary for _, n, salary in staff)
    rent = sum(area.values()) * rent_rate
    warehouse = area["Склад"] * rent_rate + pay_factor * sum(
        n * salary for name, n, salary in staff if name == "Склад"
    )
    fixed = (payroll * pay_factor + rent) / weeks
    print("Оклады, расходы на персонал, аренда, склад за месяц:",
          payroll, payroll * pay_factor, rent, warehouse)
    rows = []
    for i, name in enumerate(("A1", "B1")):
        costs = [row[1 + 2*i] * row[2 + 2*i] for row in materials]
        parts = sum(costs[:-1])
        inputs = sum(costs)
        direct = inputs + equipment[i]
        common = (fixed - warehouse / weeks) * labor[i] / total(labor)
        storage = warehouse / weeks * places[i] / sum(places) / volume[i]
        holding = holding_rate * (inputs * input_weeks + direct * finished_weeks)
        full = direct + common + storage + holding
        rows.append((parts, costs[-1], inputs, direct, common, storage, holding, full))
        print(name, "хранение готового изделия за неделю", direct * holding_rate)
    labels = ("Закупки с тарой", "Сырьё", "Все материалы", "Переменные",
              "Общие без склада", "Склад", "Капитал в запасах", "Итого")
    for label, pair in zip(labels, zip(*rows)):
        print(label, *(round(x, 4) for x in pair), round(total(pair), 2),
              round(total(pair) * weeks, 2))
    assert isclose(total([r[-1] for r in rows]),
                   fixed + total([r[3] + r[6] for r in rows]))


if __name__ == "__main__":
    calculate()
