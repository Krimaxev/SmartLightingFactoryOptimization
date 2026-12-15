"""Сценарии входного контроля. Запуск из корня: python -m app.optimization.quality."""
import json
from copy import deepcopy
from pathlib import Path
from .api import solve_model


def accepted(model, defect_percent):
    """Брак известен после приёмки до выбора плана. Округление вниз до целого модуля."""
    if type(defect_percent) is not int or not 0 <= defect_percent <= 100:
        raise ValueError("Укажите целую долю брака от 0 до 100 процентов.")
    data = deepcopy(model)
    material = data["materials"][0]
    material["initial"] = material["initial"] * (100 - defect_percent) // 100
    data["name"] += f" · брак модулей {defect_percent}%"
    return data


def main():
    source = Path(__file__).resolve().parents[1] / "data/experiments/model-19.json"
    model = json.loads(source.read_text(encoding="utf-8"))
    expected = 0
    for defect, probability in [(0, .6), (2, .3), (5, .1)]:
        data = accepted(model, defect)
        result = solve_model(data)
        quantity = sum(row["made"] for row in result["rows"] if row["name"] == data["items"][1]["name"])
        print(defect, data["materials"][0]["initial"], quantity, round(result["value"], 2))
        expected += probability * result["value"]
    print(f"Ожидаемая прибыль до постоянных расходов: {expected:.2f}")


if __name__ == "__main__":
    main()
