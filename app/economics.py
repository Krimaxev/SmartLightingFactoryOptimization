"""Сценарии сбыта. Запуск из корня: python3 -B app/economics.py."""
from math import ceil, isclose
try:
    from . import costs as c
except ImportError:
    import costs as c

contracts = (2000, 1000)
wholesale = (950, 3700)
retail = (1390, 5490)
delivery_b2b = (20, 100)
delivery_b2c = (80, 250)
fee = .20
scenarios = ((.2, (1000, 300)), (.6, (2000, 600)), (.2, (3000, 900)))
fixed = sum(n*s for _, n, s in c.staff)*c.pay_factor + sum(c.area.values())*c.rent_rate
inputs = tuple(sum(row[j]*row[j+1] for row in c.materials) for j in (1, 3))
direct = tuple(x+y for x, y in zip(inputs, c.equipment))
capital = tuple(c.holding_rate*(c.input_weeks*x+c.finished_weeks*y)
                for x, y in zip(inputs, direct))
net_b2b = tuple(p-d for p,d in zip(wholesale, delivery_b2b))
net_b2c = tuple(round(p*(1-fee)-d, 2) for p,d in zip(retail, delivery_b2c))


def dot(a, b):
    return sum(x*y for x,y in zip(a,b))


def monthly(sales):
    """Устойчивые продажи при выпуске по спросу. Мощности проверяются отдельно."""
    qty = tuple(x+y for x,y in zip(contracts, sales))
    revenue = (dot(contracts, wholesale)+dot(sales, retail))*c.weeks
    selling = (dot(contracts, delivery_b2b)+dot(sales, delivery_b2c)
               +fee*dot(sales, retail))*c.weeks
    production = fixed+(dot(qty,direct)+dot(qty,capital))*c.weeks
    profit = revenue-selling-production
    return revenue, selling, production, profit, profit/revenue, profit/(production+selling)


def loads(plan):
    a,b = plan
    return .8*a, 2*b, 1.5*b, 3*a+8*b, a+3*b, a+2*b


def feasible(plan):
    return all(t <= 4320*n for t,n in zip(loads(plan), (1,1,1,6,3,2)))


def weekly(plan, stock):
    """Ожидаемые релевантные затраты последней недели без выкупной стоимости."""
    assert feasible(plan)
    available = tuple(x+y-b for x,y,b in zip(plan, stock, contracts))
    assert min(available) >= 0
    production = dot(plan, direct)
    holding = lost = 0
    for prob, demand in scenarios:
        for i, (a, d) in enumerate(zip(available, demand)):
            holding += prob*max(a-d,0)*direct[i]*c.holding_rate
            lost += prob*max(d-a,0)*net_b2c[i]
    return production, holding, lost, production+holding+lost


if __name__ == "__main__":
    for _,sales in scenarios:
        qty = tuple(a+b for a,b in zip(contracts, sales))
        if feasible(qty):
            print("Розница", sales, "выручка, сбыт, производство, прибыль,",
                  "рентабельность продаж и затрат:", *(round(x, 4) for x in monthly(sales)))
        else:
            print("Розница", sales, "превышает мощности без запаса")
    base = monthly((0,0))[3]
    target = monthly((2000,600))[3]
    fraction = -base/(target-base)
    print("Только договоры", base, "доля розницы", fraction,
          "партий 10+3", ceil(200*fraction))
    assert isclose(monthly((2000*fraction,600*fraction))[3], 0, abs_tol=1e-6)
    assert not feasible((5000,1900))
    stock = (0,535)
    plans = []
    for i in range(2):
        def unit_cost(x):
            balance = stock[i]+x-contracts[i]
            return direct[i]*x+sum(p*(max(d[i]-balance,0)*net_b2c[i]
                +max(balance-d[i],0)*direct[i]*c.holding_rate) for p,d in scenarios)
        bounds = [contracts[i]+d[i]-stock[i] for _,d in scenarios]
        plans.append((min(range(max(0,contracts[i]-stock[i]),max(bounds)+1),
                          key=unit_cost),max(bounds)))
    # Если независимые минимумы совместно допустимы, они оптимальны и с ограничениями.
    usual, guaranteed = tuple(zip(*plans))
    for plan in (usual,guaranteed):
        print(plan, loads(plan), weekly(plan,stock))
    print("Цена гарантии", weekly(guaranteed,stock)[3]-weekly(usual,stock)[3])
