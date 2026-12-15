"""Повторяемый эксперимент с одним прогнозом спроса и двумя факторами."""
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from optimization.api import solve_model as solve
from production.models import Calculation


def cases():
    source = Path(__file__).resolve().parents[3] / "data" / "model.json"
    for title, storage, arrival in [
        ("01 · Без склада, поставка на 3-й неделе", False, 3),
        ("02 · Со складом, поставка на 3-й неделе", True, 3),
        ("03 · Со складом, поставка на 4-й неделе", True, 4),
        ("04 · Со складом, без поставки", True, None),
    ]:
        model = json.loads(source.read_text())
        model.update(name=title, rules=[])
        model["items"][1]["demand"] = "1600;1600;1600;2000"
        if not storage:
            for product in model["items"]:
                product["limit"] = "0"
        incoming = ["0"] * 4
        if arrival:
            incoming[arrival-1] = "11200"
        model["materials"][0].update(initial=16500, values=";".join(incoming))
        yield model


class Command(BaseCommand):
    help = "Добавить четыре контрольных плана без перезаписи прежних расчётов"

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, *args, username, **kwargs):
        user = get_user_model().objects.select_for_update().filter(username=username).first()
        if user is None:
            raise CommandError("Пользователь не найден.")
        for model in cases():
            inputs = {"kind": "milp", "model": model, "experiment": "supply-v1"}
            run = Calculation.objects.filter(author=user, inputs=inputs).first()
            if run is None:
                run = Calculation.objects.create(author=user, inputs=inputs, result=solve(model))
            self.stdout.write(f"№ {run.pk}  {model['name']}  {run.result['value']:.2f} ₽")
