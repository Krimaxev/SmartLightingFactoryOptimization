from django.test import TestCase
from django.contrib.auth.models import User
from .models import Calculation, Product, WorkCenter, Operation


class HistoryTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("owner", password=None)
        self.other = User.objects.create_superuser("other", password=None)
        self.client.force_login(self.owner)
        self.p = Product.objects.create(name="Лампа", code="A1", stock=450)
        self.center = WorkCenter.objects.create(name="Сборка", capacity=4320)
        Operation.objects.create(center=self.center, product=self.p, minutes=2)

    def model(self, name="Модель", goal="profit"):
        model = dict(name=name, goal=goal, weeks=1,
                     items=[dict(name="A1 · Лампа", initial=50)],
                     resources=[dict(name="Сборка", values="4200", rates=[3])])
        return Calculation.objects.create(author=self.owner, inputs=dict(kind="milp", model=model),
            result=dict(goal=goal, value=200, rows=[dict(name="A1 · Лампа", week=1, made=900,sold=930,stock=20)]))

    def scenario(self):
        return Calculation.objects.create(author=self.owner,
            inputs=dict(form=dict(horizon=1,peak="last"),centers=["Сборка"],
                        problem=dict(initial=[0,0], weeks=[dict(resources=[[3,8,4000]])])),
            result=dict(runs=[dict(cost=100,rows=[dict(plan=[800,100],demand=[750,150],lost=[0,50],end=[50,0])]),dict(cost=120)],delta=20))

    def test_isolation(self):
        a,b = self.scenario(), self.model()
        models = self.client.get("/history/?type=models")
        self.assertContains(models, f"/model/{b.pk}/")
        self.assertNotContains(models, f"/planning/{a.pk}/")
        scenarios = self.client.get("/history/?type=scenarios")
        self.assertContains(scenarios, f"/planning/{a.pk}/copy/")
        self.assertNotContains(scenarios, f"/planning/{b.pk}/")
        self.assertEqual(scenarios.context["counts"], dict(models=1,scenarios=1))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/history/").context["counts"], dict(models=0,scenarios=0))
        self.assertEqual(self.client.get(f"/?run={a.pk}").status_code,404)
        self.assertEqual(self.client.get(f"/?run={b.pk}").status_code,404)
        self.assertEqual(self.client.get("/?run=abc").status_code,404)

    def test_pagination(self):
        for i in range(13):
            self.model(f"План-{i:02d}")
        self.model("Другая цель","cost")
        url = "/history/?type=models&goal=profit"
        page = self.client.get(url)
        self.assertContains(page, "goal=profit&amp;page=2")
        self.assertNotContains(page, "Другая цель")
        self.assertContains(self.client.get(url+"&page=2"), "План-00")

    def test_dashboard(self):
        self.assertContains(self.client.get("/"), "Пока нет расчётов")
        a = self.scenario()
        self.assertContains(self.client.get("/history/"), f"/planning/{a.pk}/copy/")
        self.model()
        response = self.client.get("/")
        self.assertContains(response, "Отличается")
        self.assertEqual(response.context["comparison"][0], ("A1 · Лампа",450,50,900,930,20))
        self.assertEqual(response.context["details"][0], ("Сборка",4320,"4200","A1 · Лампа",2,3))
        self.assertEqual(self.client.get(f"/?run={a.pk}").context["comparison"][0], ("A1",450,0,800,750,50))
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock,450)

    def test_confirm_clear(self):
        own = self.model()
        cost = self.model(goal="cost")
        scenario = self.scenario()
        other = self.model()
        other.author = self.other
        other.save()
        url = "/history/clear/"
        preview = self.client.get(url+"?type=models&goal=profit")
        self.assertEqual(preview.context["count"], 1)
        self.assertEqual(Calculation.objects.count(), 4)
        later = self.model()
        token = preview.context["token"]
        self.assertEqual(self.client.post(url, {"token":token+"!"}).status_code,400)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url, {"token":token}).status_code,400)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(url, {"token":token}),"/history/?type=models&goal=profit")
        self.assertFalse(Calculation.objects.filter(pk=own.pk).exists())
        self.assertEqual(Calculation.objects.count(),4)
        for scope, expected in [(f"models&pk={later.pk}",1),("scenarios",1),("all",1)]:
            response = self.client.get(url+"?type="+scope)
            self.assertEqual(response.context["count"],expected)
            self.client.post(url,{"token":response.context["token"]})
        self.assertEqual(Calculation.objects.get(),other)
        self.assertEqual(Product.objects.get(pk=self.p.pk).stock,450)

    def test_clear_pages_and_invalid_scope(self):
        for i in range(13):
            self.model()
        url="/history/clear/"
        self.assertEqual(self.client.get(url+"?type=models").context["count"],13)
        for query in ("", "?type=other","?type=models&goal=unknown","?type=scenarios&goal=max"):
            self.assertEqual(self.client.get(url+query).status_code,404)
        self.assertEqual(self.client.post(url).status_code,400)
        self.assertEqual(Calculation.objects.count(),13)

    def test_supply_comparison(self):
        from django.core.management import call_command
        from io import StringIO
        for _ in range(2):
            call_command("demo_plans", self.owner.username, stdout=StringIO())
        url = "/history/experiment/"
        response = self.client.get(url)
        plans = response.context["plans"]
        self.assertEqual([p["value"] for p in plans], [26890600,27375225.05,25461290.20,20676000])
        self.assertEqual([p["totals"][1]["lost"] for p in plans], [0,0,800,2800])
        self.assertEqual(plans[0]["totals"][0]["lost"], 700)
        self.assertEqual(plans[1]["gap"], 0)
        self.assertContains(self.client.get("/history/?type=models"),url)
        self.client.force_login(self.other)
        self.assertFalse(self.client.get(url).context["plans"])
        self.assertNotContains(self.client.get("/history/?type=models"),url)
