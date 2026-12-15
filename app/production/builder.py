from economics import direct, net_b2c
from costs import holding_rate
from .models import Product, WorkCenter


def example():
    products = list(Product.objects.order_by("code"))
    items = []
    for p in products:
        preset = {"A1": (0, 100, 4000, 2000, 2000), "B1": (1, 50, 1600, 1000, 1000)}
        i, batch, demand, contract, limit = preset.get(p.code, (None, 1, 0, 0, p.stock))
        cost = direct[i] if i is not None else 0
        price = net_b2c[i] if i is not None else 0
        holding = round(cost * holding_rate, 6)
        items.append(dict(name=f"{p.code} · {p.name}", initial=p.stock, batch=str(batch),
                          limit=str(max(limit, p.stock)), demand=str(demand), contract=str(contract),
                          cost=cost, holding=holding, price=price, penalty=price, fine=0,
                          weights=[cost, 0, holding, price, 0]))
    resources = []
    for center in WorkCenter.objects.order_by("pk").prefetch_related("operations"):
        rates = {op.product_id: float(op.minutes) for op in center.operations.all()}
        resources.append(dict(name=center.name, values=str(center.capacity),
                              rates=[rates.get(p.pk, 0) for p in products]))
    materials = []
    if any(p.code == "B1" for p in products):
        materials.append(dict(name="Модули B1, шт.", initial=30000, reserve=500,
                              values="0", rates=[4 if p.code == "B1" else 0 for p in products]))
    return dict(name="План цеха", weeks=4, goal="cost", items=items,
                resources=resources, materials=materials, rules=[])
