import json

from django.contrib import messages
from django.core import signing
from django.http import Http404, HttpResponseBadRequest
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from .history import GOALS, dashboard_context, history_context, sections

from .forms import PlanForm, with_rates
from .planning import compare

from .models import Product, WorkCenter, Calculation


def factory_access(view):
    return login_required(
        permission_required(
            [
                "production.view_product",
                "production.view_workcenter",
                "production.view_operation",
            ],
            raise_exception=True,
        )(view)
    )


@factory_access
def dashboard(request):
    products = list(Product.objects.order_by("code"))
    rows = []
    for center in WorkCenter.objects.order_by("pk").prefetch_related("operations"):
        rates = {op.product_id: op.minutes for op in center.operations.all()}
        rows.append((center, [rates.get(product.pk) for product in products]))
    return render(
        request, "production/dashboard.html", dashboard_context(request, products, rows)
    )


@factory_access
def planning(request, pk=None):
    initial = {
        "stock_" + p.code[0].lower(): p.stock
        for p in Product.objects.filter(code__in=["A1", "B1"])
    }
    if len(initial) != 2:
        return render(request, "production/plan.html", {"missing": True})
    if pk is not None:
        original = get_object_or_404(Calculation, author=request.user, pk=pk)
        if original.inputs.get("kind") == "milp":
            return redirect("edit_model", pk=pk)
        initial = with_rates(original.inputs["form"], original.inputs["problem"])
        initial["arrivals"] = ", ".join(map(str, initial["arrivals"]))
    form = PlanForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and "preview" in request.POST:
        try:
            upload = request.FILES.get("settings")
            if upload is None or upload.size > 2_000_000:
                raise ValueError
            source = json.loads(upload.read().decode("utf-8-sig"))
            if not isinstance(source, dict):
                raise ValueError
            if "inputs" in source:
                snapshot = source["inputs"]
                values = with_rates(snapshot["form"], snapshot["problem"])
            else:
                values = with_rates(source)
            if not isinstance(values, dict) or set(values) != set(form.fields):
                raise ValueError
            if not isinstance(values["arrivals"], list):
                raise ValueError
            values["arrivals"] = ",".join(map(str, values["arrivals"]))
            form = PlanForm(values)
            form.is_valid()
        except (ValueError, KeyError, TypeError, RecursionError):
            return render(
                request,
                "production/plan.html",
                {
                    "form": PlanForm(initial=initial),
                    "upload_error": "Проверьте поля и кодировку JSON. Допустимо до 2 МБ.",
                },
                status=400,
            )
    elif request.method == "POST" and form.is_valid():
        try:
            inputs, result = compare(form.cleaned_data)
        except ValueError as exc:
            form.add_error(None, str(exc))
        else:
            run = Calculation.objects.create(
                author=request.user, inputs=inputs, result=result
            )
            return redirect("result", pk=run.pk)
    return render(request, "production/plan.html", {"form": form, "copy_id": pk})


@factory_access
def history(request):
    return render(request, "production/history.html", history_context(request))


@factory_access
def result(request, pk, download=False):
    run = get_object_or_404(Calculation, author=request.user, pk=pk)
    if download:
        response = JsonResponse(
            {
                "version": 2 if run.inputs.get("kind") == "milp" else 1,
                "id": run.pk,
                "created": run.created,
                "inputs": run.inputs,
                "result": run.result,
            },
            json_dumps_params={"ensure_ascii": False, "allow_nan": False},
        )
        response["Content-Disposition"] = f'attachment; filename="plan-{pk}.json"'
        return response
    if run.inputs.get("kind") == "milp":
        return render(request, "production/model_result.html", {"run": run, "report": run.result})
    labels = {
        key: dict(PlanForm.base_fields[key].choices)[run.inputs["form"][key]]
        for key in ("peak", "path")
    }
    chart = [
        {"name": r["label"], "rows": r["rows"]}
        for r in run.result["runs"]
        if r["feasible"]
    ]
    return render(
        request,
        "production/result.html",
        {"run": run, "report": run.result, "chart": chart, "labels": labels},
    )


@factory_access
def builder(request, pk=None):
    from optimization.api import solve_model as solve
    from .builder import example

    if request.method == "POST":
        try:
            data = json.loads(request.body)
            if not isinstance(data, dict):
                raise ValueError
            output = solve(data)
        except (ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError) as exc:
            message = str(exc) if type(exc) is ValueError and str(exc) else "Проверьте структуру модели и значения полей."
            return JsonResponse({"error": message}, status=400)
        run = Calculation.objects.create(
            author=request.user, inputs={"model": data, "kind": "milp"}, result=output
        )
        return JsonResponse({"url": reverse("result", args=[run.pk])})
    if pk is None:
        model = example()
    else:
        run = get_object_or_404(Calculation, pk=pk, author=request.user, inputs__kind="milp")
        model = run.inputs["model"]
    return render(request, "production/builder.html", {"model": model})


@factory_access
@require_http_methods(["GET", "POST"])
def clear_history(request):
    """Подтверждение относится к записям, существовавшим при открытии страницы."""
    mine = Calculation.objects.filter(author=request.user)
    salt = f"production.history.clear.{request.user.pk}"
    if request.method == "POST":
        try:
            snapshot = signing.loads(request.POST.get("token", ""), salt=salt, max_age=600)
        except signing.BadSignature:
            return HttpResponseBadRequest("Подтверждение недействительно. Откройте историю заново.")
        count, _ = mine.filter(pk__in=snapshot["ids"]).delete()
        messages.success(request, f"Удалено расчётов — {count}.")
        return redirect(snapshot["back"])

    tab = request.GET.get("type")
    goal = request.GET.get("goal")
    targets = {"models": "Конструктор", "scenarios": "Сценарии спроса", "all": "Оба раздела"}
    if tab not in targets or (goal is not None and (tab != "models" or goal not in GOALS)):
        raise Http404
    back = reverse("history")
    if tab != "all":
        back += f"?type={tab}"
        models, scenarios = sections(mine)
        mine = models if tab == "models" else scenarios
    if goal:
        mine = mine.filter(inputs__model__goal=goal)
        back += f"&goal={goal}"
    if "pk" in request.GET:
        key = request.GET["pk"]
        if not key.isascii() or not key.isdigit() or len(key) > 18:
            raise Http404
        mine = mine.filter(pk=int(key))
    ids = list(mine.values_list("pk", flat=True))
    if not ids:
        raise Http404
    token = signing.dumps({"ids": ids, "back": back}, salt=salt, compress=True)
    return render(request, "production/clear_history.html", {
        "token": token, "back": back, "section": targets[tab], "goal": GOALS.get(goal),
        "count": len(ids), "ids": ids[:12], "more": max(0, len(ids)-12),
    })


@factory_access
def experiment(request):
    runs = Calculation.objects.filter(
        author=request.user, inputs__kind="milp", inputs__experiment="supply-v1"
    ).order_by("inputs__model__name")
    plans = []
    for run in runs:
        model = run.inputs["model"]
        rows = run.result["rows"]
        totals = []
        for item in model["items"]:
            line = [r for r in rows if r["name"] == item["name"]]
            totals.append({k: sum(r[k] for r in line) for k in ("sold", "lost", "made")})
        plans.append(dict(pk=run.pk, name=model["name"], totals=totals,
                          value=round(run.result["value"], 2)))
    best = max((p["value"] for p in plans), default=0)
    for p in plans:
        p["gap"] = round(best - p["value"], 2)
        p["width"] = round(100 * p["value"] / best) if best else 0
    return render(request, "production/experiment.html", {"plans": plans})


@factory_access
@require_http_methods(["GET", "POST"])
def edit_factory(request, kind, pk=None):
    from django.core.exceptions import PermissionDenied
    from django.db import transaction
    from django.forms import inlineformset_factory, modelform_factory
    from .models import Operation

    if kind not in ("product", "center"):
        raise Http404
    product = kind == "product"
    model = Product if product else WorkCenter
    action = "change" if pk is not None else "add"
    permissions = [f"production.{action}_{model._meta.model_name}"]
    if not product:
        permissions.append("production.add_operation")
        if pk is not None:
            permissions.append("production.change_operation")
    if not request.user.has_perms(permissions):
        raise PermissionDenied

    obj = get_object_or_404(model, pk=pk) if pk is not None else model()
    fields = ("code", "name", "stock") if product else ("name", "capacity")
    data = request.POST if request.method == "POST" else None
    form = modelform_factory(model, fields=fields)(data, instance=obj)
    operations = None
    if not product:
        formset = inlineformset_factory(
            WorkCenter, Operation, fields=("product", "minutes"), extra=1, can_delete=False
        )
        operations = formset(data, instance=obj)
    if data is not None and form.is_valid() and (operations is None or operations.is_valid()):
        with transaction.atomic():
            form.save()
            if operations is not None:
                operations.save()
        messages.success(request, "Данные цеха обновлены.")
        return redirect(reverse("dashboard") + "#factory")
    return render(request, "production/edit_factory.html", dict(
        form=form, operations=operations, product=product, editing=pk is not None,
    ))
