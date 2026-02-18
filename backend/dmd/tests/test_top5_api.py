#docker compose exec backend python manage.py test dmd

from decimal import Decimal
from django.urls import reverse
from rest_framework.test import APITestCase

from dmd.models import Supplier, Amp, Vmpp, DtInfo, Ampp, Price


class TestTop5ResidualProfitAPI(APITestCase):
    def setUp(self):
        supplier = Supplier.objects.create(cd="S1", desc="Supplier 1")
        amp = Amp.objects.create(apid="A1", supplier=supplier)

        vmpp = Vmpp.objects.create(vppid="V1", nm="DT Part VIII | Listing 1")
        DtInfo.objects.create(
            vmpp=vmpp,
            price=Decimal("10.00"),
            dt="Part VIII",
            pay_catcd="01",
        )

        for i, purchase in enumerate(["1.00", "2.00", "3.00", "4.00", "5.00", "6.00"], start=1):
            ampp = Ampp.objects.create(
                appid=f"P{i}",
                vmpp=vmpp,
                amp=amp,
                nm=f"Product {i}",
            )
            Price.objects.create(ampp=ampp, price=Decimal(purchase))

        self.url = reverse("rp-top5", kwargs={"vppid": "V1"})

    def test_top5_returns_expected_shape_and_sort(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertIn("listing", data)
        self.assertIn("top5", data)

        listing = data["listing"]
        self.assertEqual(listing["vppid"], "V1")
        self.assertEqual(listing["dt"], "Part VIII")
        self.assertEqual(listing["pay_catcd"], "01")

        top5 = data["top5"]
        self.assertEqual(len(top5), 5)

        required = {
            "appid",
            "gtin",
            "product_name",
            "supplier",
            "purchase_price",
            "residual_profit_per_pack",
        }
        for row in top5:
            self.assertTrue(required.issubset(row.keys()))

        residuals = [Decimal(str(r["residual_profit_per_pack"])) for r in top5]
        self.assertEqual(residuals, sorted(residuals, reverse=True))

        self.assertEqual(top5[0]["appid"], "P1")

    def test_unknown_vppid_returns_404(self):
        url = reverse("rp-top5", kwargs={"vppid": "DOES_NOT_EXIST"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

