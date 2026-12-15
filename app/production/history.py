from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404
from .models import Calculation


GOALS = {"cost": "Минимум затрат", "profit": "Максимум прибыли",
         "min": "Своя функция · минимум", "max": "Своя функция · максимум"}


def sections(mine):
    models = mine.filter(inputs__kind="milp")
    scenarios = mine.filter(inputs__form__isnull=False, inputs__kind__isnull=True)
    return models, scenarios


def history_context(request):
    models, scenarios = sections(Calculation.objects.filter(author=request.user))
    demo = models.filter(inputs__experiment="supply-v1").exists()
    counts = {"models": models.count(), "scenarios": scenarios.count()}
    tab = request.GET.get("type")
    if tab not in counts:
        tab = "scenarios" if counts["scenarios"] and not counts["models"] else "models"
    goal = request.GET.get("goal")
    if tab == "models":
        if goal in GOALS:
            models = models.filter(inputs__model__goal=goal)
        else:
            goal = None
        rows = models.values("pk", "created", "inputs__model__name", "inputs__model__weeks",
                             "inputs__model__goal", "result__goal", "result__value")
    else:
        goal = None
        rows = scenarios.values("pk", "created", "inputs__form__horizon", "inputs__form__peak",
                                "result__delta", "result__runs__0__cost", "result__runs__1__cost",
                                "result__runs__2__cost")
    page = Paginator(rows.order_by("-pk"), 12).get_page(request.GET.get("page"))
    return dict(demo=demo, tab=tab, goal=goal, goals=GOALS, counts=counts, page=page)


def dashboard_context(request, products, rows):
    mine = Calculation.objects.filter(author=request.user)
    key = request.GET.get("run")
    if key is not None:
        from django.http import Http404
        if not key.isascii() or not key.isdigit() or len(key) > 18:
            raise Http404
        run = get_object_or_404(mine, pk=int(key))
    else:
        run = mine.first()
    context = dict(products=products, rows=rows, selected=run, latest=key is None)
    if run is None:
        return context
    data = run.inputs
    made, sold = {}, {}
    if data.get("kind") == "milp":
        m = data["model"]
        items = [(i["name"], i["initial"]) for i in m["items"]]
        resources = [(r["name"], r["values"], r["rates"]) for r in m["resources"]]
        plan = run.result["rows"]
        context.update(label=m["name"], kind="models", weeks=m["weeks"])
        # У старых моделей нет ссылок на справочники. Сопоставляем только точные имена.
        current = {f"{p.code} · {p.name}": p for p in products}
        for row in plan:
            name = row["name"]
            made[name] = made.get(name, 0) + row["made"]
            sold[name] = sold.get(name, 0) + row["sold"]
        end = {r["name"]: r["stock"] for r in plan if r["week"] == m["weeks"]}
    else:
        problem = data["problem"]
        items = list(zip(("A1", "B1"), problem["initial"]))
        current = {p.code: p for p in products}
        resources = [(name, r[2], r[:2]) for name, r in
                     zip(data["centers"], problem["weeks"][0]["resources"])]
        runs = run.result["runs"]
        plan = runs[0]["rows"]
        for row in plan:
            for i, name in enumerate(("A1", "B1")):
                made[name] = made.get(name, 0) + row["plan"][i]
                sold[name] = sold.get(name, 0) + row["demand"][i] - row["lost"][i]
        end = dict(zip(("A1","B1"), plan[-1]["end"])) if plan else {}
        context.update(label="Сценарии спроса · базовый план", kind="scenarios",
                       weeks=data["form"]["horizon"])
    context["comparison"] = [
        (name, current[name].stock if name in current else None, initial,
         made.get(name), sold.get(name), end.get(name))
        for name, initial in items
    ]
    centers = {center.name: (center.capacity, {p.pk: v or 0 for p,v in zip(products, rates)})
               for center, rates in rows}
    details = []
    for name, cap, rates in resources:
        today, actual = centers.get(name, (None, {}))
        for (product, _), rate in zip(items, rates):
            now = actual.get(current[product].pk) if product in current else None
            details.append((name, today, cap, product, now, rate))
    context["details"] = details
    return context
