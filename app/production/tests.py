from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase
from .models import Operation, Product, WorkCenter


class ProductionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_factory")
        cls.user = User.objects.create_user("test-analyst", password="for-test-only")

    def test_seed_preserves_edits(self):
        Product.objects.filter(code="B1").update(stock=535)
        call_command("seed_factory")
        self.assertEqual(Product.objects.get(code="B1").stock, 535)
        self.assertEqual(WorkCenter.objects.count(), 6)
        self.assertEqual(Operation.objects.count(), 9)

    def test_login_and_permissions(self):
        self.assertRedirects(self.client.get("/"), "/accounts/login/?next=/")
        response = self.client.post(
            "/accounts/login/",
            {"username": self.user.username, "password": "for-test-only"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 403)
        for group in ("Аналитик", "Планировщик"):
            self.user.groups.set([Group.objects.get(name=group)])
            response = self.client.get("/")
            self.assertContains(response, "Сборка")
            self.assertContains(response, "25920")
        self.client.post("/accounts/logout/")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_planning_export_and_privacy(self):
        from .forms import PlanForm
        from .models import Calculation

        self.user.groups.add(Group.objects.get(name="Аналитик"))
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/planning/"), "Планирование выпуска")
        data = {
            field.name: field.value() if field.value() is not None else ""
            for field in PlanForm()
        }
        data["mode"] = "all"
        response = self.client.post("/planning/", data, follow=True)
        self.assertContains(response, "Минимакс")
        run = Calculation.objects.get()
        self.assertAlmostEqual(run.result["delta"], 414299.51, places=2)
        url = f"/planning/{run.pk}/export/"
        doc = self.client.get(url).json()
        self.assertEqual(doc["result"]["runs"][1]["rows"][-1]["lost"], [0, 0])
        self.assertEqual(doc["result"]["runs"][0]["rows"][-1]["lost"], [1000, 300])
        self.assertAlmostEqual(doc["result"]["runs"][2]["cost"], 50677149.05, places=2)
        from django.core.files.uploadedfile import SimpleUploadedFile

        upload = SimpleUploadedFile("plan.json", self.client.get(url).content)
        preview = self.client.post("/planning/", {"preview": "1", "settings": upload})
        self.assertTrue(preview.context["form"].is_valid())
        self.assertEqual(preview.context["form"].cleaned_data["mode"], "all")
        self.assertContains(
            self.client.post("/planning/", dict(data, high_pct=80)), "хотя бы 1%"
        )
        self.assertEqual(Calculation.objects.count(), 1)
        history = self.client.get("/history/")
        self.assertContains(history, f"/planning/{run.pk}/copy/")
        self.assertContains(history, "414")
        copy = self.client.get(f"/planning/{run.pk}/copy/")
        self.assertEqual(copy.context["form"]["mode"].value(), "all")
        self.assertContains(response, 'id="chart-data"')
        other = User.objects.create_user("other")
        other.groups.add(Group.objects.get(name="Планировщик"))
        self.client.force_login(other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(f"/planning/{run.pk}/copy/").status_code, 404)
        self.assertNotContains(self.client.get("/history/"), f"/planning/{run.pk}/")

    def test_shortage_and_purchase(self):
        from .forms import PlanForm
        from .planning import compare, modules

        data = {
            field.name: field.value() if field.value() is not None else ""
            for field in PlanForm()
        }
        form = PlanForm(dict(data, horizon=1))
        self.assertTrue(form.is_valid())
        _, result = compare(form.cleaned_data)
        self.assertNotIn("delta", result)
        self.assertIn("4280", result["runs"][1]["reason"])
        rows = [dict(plan=(0, 0)) for _ in range(4)] + [dict(plan=(0, 1600))]
        modules(
            dict(modules=900, lead=4, arrivals=[0, 0, 0, 0, 1000], reserve=500), rows
        )
        self.assertEqual(
            (rows[-1]["order"], rows[-1]["need"], rows[-1]["balance"]), (1, 5000, 500)
        )


class EditorTests(TestCase):
    def test_edit_factory(self):
        call_command("seed_factory")
        user = User.objects.create_user("editor", password="for-test-only")
        call_command("grant_editor", user.username)
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.client.force_login(user)
        self.assertContains(self.client.get("/"), "/factory/product/new/")
        product = Product.objects.get(code="A1")
        response = self.client.post(f"/factory/product/{product.pk}/", {
            "code": product.code, "name": product.name, "stock": 321,
        })
        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.stock, 321)
        center = WorkCenter.objects.get(name="Литьё")
        op = center.operations.get()
        response = self.client.post(f"/factory/center/{center.pk}/", {
            "name": center.name, "capacity": 4200,
            "operations-TOTAL_FORMS": 1, "operations-INITIAL_FORMS": 1,
            "operations-0-id": op.pk, "operations-0-product": product.pk,
            "operations-0-center": center.pk, "operations-0-minutes": "1.25",
        })
        self.assertEqual(response.status_code, 302)
        center.refresh_from_db()
        op.refresh_from_db()
        self.assertEqual(center.capacity, 4200)
        self.assertEqual(op.minutes, 1.25)
        self.assertEqual(self.client.get("/factory/product/new/").status_code, 200)
        self.assertEqual(self.client.get("/factory/center/new/").status_code, 200)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 302)
        viewer = User.objects.create_user("viewer")
        viewer.groups.add(Group.objects.get(name="Аналитик"))
        self.client.force_login(viewer)
        self.assertEqual(self.client.post("/factory/product/new/").status_code, 403)
        self.assertEqual(self.client.get(f"/factory/center/{center.pk}/").status_code, 403)

    def test_only_ordinary_accounts(self):
        from django.contrib import admin
        call_command("seed_factory")
        manager = User.objects.create_user("manager", is_staff=True)
        call_command("grant_accounts", manager.username)
        self.assertFalse(manager.has_perm("auth.change_user"))
        staff = User.objects.create_user("staff", is_staff=True)
        editor = User.objects.create_user("privileged")
        call_command("grant_editor",editor.username)
        self.client.force_login(manager)
        self.assertEqual(set(admin.site._registry), {User})
        self.assertContains(self.client.get("/admin/"), "/admin/auth/user/")
        for path in ["/admin/auth/group/","/admin/production/product/","/admin/production/workcenter/"]:
            self.assertEqual(self.client.get(path).status_code,404)
        for obj in [manager,staff,editor]:
            self.assertNotEqual(self.client.get(f"/admin/auth/user/{obj.pk}/change/").status_code,200)
            self.assertNotEqual(self.client.get(f"/admin/auth/user/{obj.pk}/password/").status_code,200)
        response = self.client.post("/admin/auth/user/add/",dict(
            username="ordinary", password1="Factory-Demo77!", password2="Factory-Demo77!",
            usable_password="true", is_staff="on",is_superuser="on"))
        self.assertEqual(response.status_code,302)
        ordinary=User.objects.get(username="ordinary")
        self.assertFalse(ordinary.is_staff or ordinary.is_superuser)
        self.assertTrue(ordinary.groups.filter(name="Планировщик").exists())
        url=f"/admin/auth/user/{ordinary.pk}/change/"
        self.assertNotContains(self.client.get(url),'name="is_staff"')
        response=self.client.post(url,dict(username="ordinary",first_name="Максим",
            groups=[Group.objects.get(name="Редактор справочников").pk],is_superuser="on"))
        self.assertEqual(response.status_code,302)
        ordinary.refresh_from_db()
        self.assertEqual(ordinary.first_name,"Максим")
        self.assertFalse(ordinary.is_active or ordinary.is_superuser)
        self.assertEqual(list(ordinary.groups.values_list("name",flat=True)),["Планировщик"])


class ObjectiveTests(TestCase):
    def test_objective_changes_plan_and_survives_copy(self):
        from .forms import PlanForm, with_rates
        from .models import Calculation

        call_command("seed_factory")
        user = User.objects.create_user("planner")
        user.groups.add(Group.objects.get(name="Планировщик"))
        self.client.force_login(user)
        data = {f.name: f.value() if f.value() is not None else "" for f in PlanForm()}
        data["horizon"] = 1
        for penalty, expected in [(1032, 4000), (0, 2000)]:
            data["penalty_a"] = penalty
            response = self.client.post("/planning/", data, follow=True)
            self.assertContains(response, "Целевая функция")
            run = Calculation.objects.latest("pk")
            self.assertEqual(run.result["runs"][0]["rows"][0]["plan"][0], expected)
            self.assertEqual(run.inputs["problem"]["penalty"][0], penalty)
            copy = self.client.get(f"/planning/{run.pk}/copy/")
            self.assertEqual(copy.context["form"]["penalty_a"].value(), penalty)
        legacy = {key: val for key, val in data.items()
                  if not key.startswith(("cost_", "holding_", "penalty_"))}
        self.assertEqual(with_rates(legacy, run.inputs["problem"])["penalty_a"], 0)
        for invalid in ("-1", "NaN", "inf", ""):
            self.assertFalse(PlanForm(dict(data, holding_b=invalid)).is_valid())


class BuilderTests(TestCase):
    def test_builder_flow(self):
        from .models import Calculation, Product
        call_command("seed_factory")
        user = User.objects.create_user("model-owner")
        user.groups.add(Group.objects.get(name="Планировщик"))
        third = Product.objects.create(name="Лента", code="C1")
        self.client.force_login(user)
        response = self.client.get("/model/")
        self.assertContains(response, "Конструктор модели")
        data = response.context["model"]
        self.assertEqual(len(data["items"]), 3)
        data["items"][-1].update(demand="20", contract="20", batch="10")
        result = self.client.post("/model/", data, content_type="application/json")
        self.assertEqual(result.status_code, 200)
        url = result.json()["url"]
        self.assertContains(self.client.get(url), third.name)
        saved = Calculation.objects.get()
        self.assertEqual(saved.result["rows"][2]["made"], 20)
        self.assertContains(self.client.get("/history/"), data["name"])
        self.assertEqual(self.client.get(url+"export/").json()["inputs"]["model"], data)
        self.assertEqual(self.client.get(url+"copy/", follow=True).context["model"], data)
        data["items"][0]["batch"] = "0"
        self.assertEqual(self.client.post("/model/",data,content_type="application/json").status_code,400)
        self.assertEqual(Calculation.objects.count(),1)
        other = User.objects.create_user("model-other")
        other.groups.add(Group.objects.get(name="Планировщик"))
        self.client.force_login(other)
        for path in [url, url+"export/", url+"copy/", f"/model/{saved.pk}/"]:
            self.assertEqual(self.client.get(path).status_code,404)


class SupplyTests(TestCase):
    def test_envelope_matches_every_path(self):
        from itertools import product
        from optimization.examples import small
        from optimization.bellman import InventoryDP, restore
        from .planning import supply_envelope
        from dataclasses import replace
        p = small()
        w = replace(p.weeks[0], demand=((.5, (0, 0)), (.5, (0, 1))))
        p = replace(p, weeks=(w, w, p.weeks[-1]))
        r = InventoryDP().solve(p)
        paths = [restore(p, r, path) for path in product(range(2), repeat=3)]
        envelope = supply_envelope(p, r.policy, dict(modules=4, arrivals=[0, 4], reserve=1))
        for t, row in enumerate(envelope, 1):
            worst = max(sum(4*q[1][1] for q in path[:t]) for path in paths)
            self.assertEqual(row["used"], worst)
            self.assertEqual(row["margin"], (3 if t == 1 else 7) - worst)
