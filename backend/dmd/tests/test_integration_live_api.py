#RUN_DMD_INTEGRATION_TESTS=1 docker compose exec backend python manage.py test dmd.tests.test_integration_live_api dmd.tests.test_integration_counts


import os
from decimal import Decimal
from django.test import TestCase
from unittest import skipUnless
from dmd.models import Supplier, Amp, Vmpp, DtInfo, Ampp, Price
from rest_framework.test import APIClient
from dmd.models import Vmpp


@skipUnless(os.getenv("RUN_DMD_INTEGRATION_TESTS") == "1", "integration-only")
class TestLiveTop5Endpoint(TestCase):
    databases = {"default"}  # explicit

    def test_top5_endpoint_returns_real_data(self):
        # pick a real VPPID with DtInfo present
        vmpp = Vmpp.objects.filter(dtinfo__isnull=False).first()
        self.assertIsNotNone(vmpp, "No VMPP with DtInfo found in DB")

        client = APIClient()
        url = f"/api/rp/vmpp/{vmpp.vppid}/top5/"
        resp = client.get(url)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertIn("listing", data)
        self.assertIn("top5", data)

        self.assertEqual(data["listing"]["vppid"], vmpp.vppid)
        self.assertLessEqual(len(data["top5"]), 5)

        # business rule: purchase_price > 0
        for row in data["top5"]:
            self.assertGreater(Decimal(str(row["purchase_price"])), 0)
