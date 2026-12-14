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
        response = self.client.post("/admin/login/", {
            "username": user.username, "password": "for-test-only", "next": "/admin/",
        })
        self.assertRedirects(response, "/admin/")
        product = Product.objects.get(code="A1")
        response = self.client.post(f"/admin/production/product/{product.pk}/change/", {
            "code": product.code, "name": product.name, "stock": 321,
        })
        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.stock, 321)
        center = WorkCenter.objects.get(name="Литьё")
        op = center.operations.get()
        response = self.client.post(f"/admin/production/workcenter/{center.pk}/change/", {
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
        self.assertEqual(self.client.get("/admin/production/product/add/").status_code, 200)
        self.assertEqual(self.client.get("/admin/auth/user/").status_code, 403)
        self.assertEqual(self.client.get(f"/admin/production/product/{product.pk}/delete/").status_code, 403)
