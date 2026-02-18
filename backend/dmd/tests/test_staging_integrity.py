#docker compose exec backend python manage.py test dmd

from django.test import TestCase
from dmd.models import (
    StgDtInfo, StgVmpp, StgAmppType, StgPriceInfoType, StgAmpType, StgSupplier
)

class TestStagingIntegrity(TestCase):
    """
    Validates that staging joins are structurally sound.
    Assumes staging has been imported (integration-style test).
    """

    databases = {"default"}

    def test_orphans_are_zero(self):
        dtinfo_vpp_orphans = StgDtInfo.objects.exclude(vppid__isnull=True).exclude(
            vppid__in=StgVmpp.objects.values_list("vppid", flat=True)
        ).count()

        ampp_vpp_orphans = StgAmppType.objects.exclude(vppid__isnull=True).exclude(
            vppid__in=StgVmpp.objects.values_list("vppid", flat=True)
        ).count()

        price_app_orphans = StgPriceInfoType.objects.exclude(appid__isnull=True).exclude(
            appid__in=StgAmppType.objects.values_list("appid", flat=True)
        ).count()

        amp_apid_orphans = StgAmpType.objects.exclude(apid__isnull=True).exclude(
            apid__in=StgAmppType.objects.values_list("apid", flat=True)
        ).count()

        supplier_orphans = StgAmpType.objects.exclude(suppcd__isnull=True).exclude(
            suppcd__in=StgSupplier.objects.values_list("cd", flat=True)
        ).count()

        self.assertEqual(dtinfo_vpp_orphans, 0)
        self.assertEqual(ampp_vpp_orphans, 0)
        self.assertEqual(price_app_orphans, 0)
        self.assertEqual(amp_apid_orphans, 0)
        self.assertEqual(supplier_orphans, 0)

    def test_key_null_rates_are_zero(self):
        self.assertEqual(StgDtInfo.objects.filter(vppid__isnull=True).count(), 0)
        self.assertEqual(StgVmpp.objects.filter(vppid__isnull=True).count(), 0)
        self.assertEqual(StgAmppType.objects.filter(appid__isnull=True).count(), 0)
        self.assertEqual(StgAmppType.objects.filter(vppid__isnull=True).count(), 0)
        self.assertEqual(StgAmppType.objects.filter(apid__isnull=True).count(), 0)
        self.assertEqual(StgPriceInfoType.objects.filter(appid__isnull=True).count(), 0)
        self.assertEqual(StgAmpType.objects.filter(apid__isnull=True).count(), 0)
        self.assertEqual(StgAmpType.objects.filter(suppcd__isnull=True).count(), 0)
        self.assertEqual(StgSupplier.objects.filter(cd__isnull=True).count(), 0)
