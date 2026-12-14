import json

from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.core.paginator import Paginator

from .forms import PlanForm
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
        request, "production/dashboard.html", {"products": products, "rows": rows}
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
        initial = original.inputs["form"].copy()
        initial["arrivals"] = ", ".join(map(str, initial["arrivals"]))
    form = PlanForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and "preview" in request.POST:
        try:
            upload = request.FILES.get("settings")
            if upload is None or upload.size > 2_000_000:
                raise ValueError
            source = json.loads(upload.read().decode("utf-8-sig"))
            values = source["inputs"]["form"] if "inputs" in source else source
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
    runs = Calculation.objects.filter(author=request.user).values(
        "pk",
        "created",
        "inputs__form__horizon",
        "inputs__form__peak",
        "result__delta",
        "result__runs__0__cost",
    )
    page = Paginator(runs, 12).get_page(request.GET.get("page"))
    return render(request, "production/history.html", {"page": page})


@factory_access
def result(request, pk, download=False):
    run = get_object_or_404(Calculation, author=request.user, pk=pk)
    if download:
        response = JsonResponse(
            {
                "version": 1,
                "id": run.pk,
                "created": run.created,
                "inputs": run.inputs,
                "result": run.result,
            },
            json_dumps_params={"ensure_ascii": False, "allow_nan": False},
        )
        response["Content-Disposition"] = f'attachment; filename="plan-{pk}.json"'
        return response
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
