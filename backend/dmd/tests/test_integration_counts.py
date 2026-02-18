#RUN_DMD_INTEGRATION_TESTS=1 docker compose exec backend python manage.py test dmd.tests.test_integration_live_api dmd.tests.test_integration_counts

import os

from django.test import TestCase
from unittest import skipUnless
from dmd.models import Supplier, Amp, Vmpp, DtInfo, Ampp, Price


@skipUnless(os.getenv("RUN_DMD_INTEGRATION_TESTS") == "1", "integration-only")
class TestLiveCounts(TestCase):
    databases = {"default"}

    def test_dtinfo_coverage(self):
        self.assertGreater(DtInfo.objects.count(), 1000)  # or your expected 8693-ish threshold

    def test_core_tables_nonempty(self):
        self.assertGreater(Supplier.objects.count(), 100)
        self.assertGreater(Amp.objects.count(), 1000)
        self.assertGreater(Vmpp.objects.count(), 1000)
        self.assertGreater(Ampp.objects.count(), 1000)
        self.assertGreater(Price.objects.count(), 1000)
