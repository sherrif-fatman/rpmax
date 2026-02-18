#docker compose exec backend python manage.py test dmd

from decimal import Decimal
from django.test import TestCase
from dmd.models import Supplier, Amp, Vmpp, DtInfo, Ampp, Price


class TestNormalizationIntegrity(TestCase):
    def setUp(self):
        # Create a minimal normalized graph (main DB)
        sup = Supplier.objects.create(cd="S1", desc="Supplier 1")
        amp = Amp.objects.create(apid="A1", supplier=sup)
        vmpp = Vmpp.objects.create(vppid="V1", nm="Listing 1")
        DtInfo.objects.create(vmpp=vmpp, price=Decimal("10.00"), dt="Part VIII", pay_catcd="01")

        ampp = Ampp.objects.create(appid="P1", vmpp=vmpp, amp=amp, nm="Product 1")
        Price.objects.create(ampp=ampp, price=Decimal("2.50"), pricedt=None)

    def test_no_missing_references(self):
        self.assertEqual(Price.objects.filter(ampp__isnull=True).count(), 0)
        self.assertEqual(Ampp.objects.filter(amp__isnull=True).count(), 0)
        self.assertEqual(Amp.objects.filter(supplier__isnull=True).count(), 0)

    def test_counts_are_nonzero_for_seed_data(self):
        self.assertEqual(Supplier.objects.count(), 1)
        self.assertEqual(Amp.objects.count(), 1)
        self.assertEqual(Vmpp.objects.count(), 1)
        self.assertEqual(DtInfo.objects.count(), 1)
        self.assertEqual(Ampp.objects.count(), 1)
        self.assertEqual(Price.objects.count(), 1)

