# from decimal import Decimal

# from django.urls import reverse
# from rest_framework.test import APITestCase

# from dmd.models import Supplier, Amp, Vmpp, DtInfo, Ampp, Price


# class TestTop5ResidualProfitAPI(APITestCase):
#     """
#     Tests the Top 5 residual profit endpoint.

#     Expected endpoint behaviour:
#       - Takes a VPPID
#       - Returns header info (dt part, listing name, dt reimbursement price, pay category)
#       - Returns top 5 APPIDs under that VPPID sorted by residual profit desc
#     """

#     def setUp(self):
#         # Minimal graph for one listing (V1)
#         supplier = Supplier.objects.create(cd="S1", desc="Supplier 1")
#         amp = Amp.objects.create(apid="A1", supplier=supplier)

#         self.vmpp = Vmpp.objects.create(vppid="V1", nm="DT Part VIII | Listing 1")
#         DtInfo.objects.create(
#             vmpp=self.vmpp,
#             price=Decimal("10.00"),
#             dt="Part VIII",
#             pay_catcd="01",
#         )

#         # Create 6 products with increasing purchase price so residual decreases
#         # dt_price is 10.00 so residuals are 9,8,7,6,5,4
#         for i, purchase in enumerate(["1.00", "2.00", "3.00", "4.00", "5.00", "6.00"], start=1):
#             appid = f"P{i}"
#             ampp = Ampp.objects.create(
#                 appid=appid,
#                 vmpp=self.vmpp,
#                 amp=amp,
#                 nm=f"Product {i}",
#             )
#             Price.objects.create(
#                 ampp=ampp,
#                 price=Decimal(purchase),
#                 pricedt=None,
#             )

#         # You may choose to name the route. If not, replace reverse(...) with hard-coded URL.
#         # Example URL: "/api/rp/top5/"
#         self.url = "/api/rp/top5/"

#     def test_top5_returns_expected_shape_and_sort(self):
#         resp = self.client.get(self.url, {"vppid": "V1"})
#         self.assertEqual(resp.status_code, 200)

#         data = resp.json()

#         # --- Header block checks ---
#         self.assertIn("listing", data)
#         listing = data["listing"]

#         # These keys should exist (you can adjust names if your response differs)
#         self.assertIn("vppid", listing)
#         self.assertIn("name", listing)
#         self.assertIn("dt", listing)
#         self.assertIn("pay_catcd", listing)
#         self.assertIn("dt_price", listing)

#         self.assertEqual(listing["vppid"], "V1")
#         self.assertEqual(listing["dt"], "Part VIII")
#         self.assertEqual(listing["pay_catcd"], "01")

#         # dt_price may be returned as string or float depending on serializer
#         self.assertTrue(str(listing["dt_price"]).startswith("10"))

#         # --- Top5 checks ---
#         self.assertIn("top5", data)
#         top5 = data["top5"]
#         self.assertLessEqual(len(top5), 5)
#         self.assertEqual(len(top5), 5)

#         # Required fields per row (matches your dashboard)
#         required = {"product_name", "supplier", "purchase_price", "residual_profit_per_pack", "appid"}
#         for row in top5:
#             self.assertTrue(required.issubset(row.keys()))

#         # Sorting: residual should be descending
#         residuals = [Decimal(str(r["residual_profit_per_pack"])) for r in top5]
#         self.assertEqual(residuals, sorted(residuals, reverse=True))

#         # First item should be P1 (purchase 1.00 residual 9.00)
#         self.assertEqual(top5[0]["appid"], "P1")
#         self.assertEqual(top5[0]["product_name"], "Product 1")
#         self.assertEqual(top5[0]["supplier"], "Supplier 1")

#     def test_missing_vppid_returns_400(self):
#         resp = self.client.get(self.url)
#         self.assertEqual(resp.status_code, 400)

#     def test_unknown_vppid_returns_404(self):
#         resp = self.client.get(self.url, {"vppid": "DOES_NOT_EXIST"})
#         self.assertEqual(resp.status_code, 404)
