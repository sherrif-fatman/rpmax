#docker compose exec backend python manage.py test dmd.tests.test_concessions


from datetime import date

from django.test import TestCase

from dmd.models.maindb import Vmpp
from dmd.models.staging import StgDtConcession
from dmd.services.concessions import (
    _parse_month_heading,
    _parse_issued_date,
    _parse_price_line,
    normalise_name,
    match_staged_concessions,
)


class ConcessionParsingTests(TestCase):
    def test_parse_month_heading(self):
        result = _parse_month_heading("March 2026")
        self.assertEqual(result, date(2026, 3, 1))

    def test_parse_issued_date(self):
        result = _parse_issued_date(
            "Drug Tariff News - March Part VIIIA reimbursement prices (issued 24 March)",
            date(2026, 3, 1),
        )
        self.assertEqual(result, date(2026, 3, 24))

    def test_parse_price_line(self):
        result = _parse_price_line("Carvedilol 6.25mg tablets 28 £2.94")
        self.assertIsNotNone(result)

        description, price, price_pence = result
        self.assertEqual(description, "Carvedilol 6.25mg tablets 28")
        self.assertEqual(str(price), "2.94")
        self.assertEqual(price_pence, 294)

    def test_normalise_name(self):
        result = normalise_name("  Folic acid   400 micrograms tablets  28 ")
        self.assertEqual(result, "folic acid 400mcg tablets 28")


class ConcessionMatchingTests(TestCase):
    def test_match_staged_concessions_exact_name(self):
        vmpp = Vmpp.objects.create(
            vppid="TEST123",
            nm="Carvedilol 6.25mg tablets 28",
            abbrevnm="",
        )

        staged = StgDtConcession.objects.create(
            month=date(2026, 3, 1),
            published_date=date(2026, 3, 24),
            raw_description="Carvedilol 6.25mg tablets 28",
            raw_price_text="£2.94",
            price="2.94",
            price_pence=294,
            match_status="pending",
            source="nhsbsa_web",
        )

        result = match_staged_concessions()

        staged.refresh_from_db()

        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["unmatched"], 0)
        self.assertEqual(staged.match_status, "matched")
        self.assertEqual(staged.matched_vppid, vmpp.vppid)

    def test_match_staged_concessions_unmatched(self):
        StgDtConcession.objects.create(
            month=date(2026, 3, 1),
            published_date=date(2026, 3, 24),
            raw_description="Something Not In Vmpp 28",
            raw_price_text="£9.99",
            price="9.99",
            price_pence=999,
            match_status="pending",
            source="nhsbsa_web",
        )

        result = match_staged_concessions()

        row = StgDtConcession.objects.get()

        self.assertEqual(result["matched"], 0)
        self.assertEqual(result["unmatched"], 1)
        self.assertEqual(row.match_status, "unmatched")
        self.assertIsNone(row.matched_vppid)