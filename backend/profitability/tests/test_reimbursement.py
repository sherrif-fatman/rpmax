from decimal import Decimal

from django.test import SimpleTestCase

from profitability.services.reimbursement import (estimate_reimbursement_for_candidate, 
CandidatePackInput, evaluate_candidate_pack)

from profitability.services.reimbursement import (
    CandidatePackInput,
    evaluate_candidate_pack,
    evaluate_candidate_packs,
    select_best_candidate,
)



# unit tests for business rules to calculate profitability, Simple test case is used becuase it is
# quick, uses pure logic and does not need to use the database
# test command: docker compose exec backend python manage.py test profitability.tests.test_reimbursement -v 2

# class EstimateReimbursementForCandidateTests(SimpleTestCase):
#     def test_normal_pack_uses_unit_reimbursement(self):
#         result = estimate_reimbursement_for_candidate(
#             prescribed_qty=36,
#             pack_size=32,
#             pack_price_pence=96,
#             spec_contcd=None,
#         )

#         self.assertEqual(result.calculation_mode, "unit")
#         self.assertEqual(result.assumption_level, "exact")
#         self.assertEqual(result.unit_price_pence, Decimal("3"))
#         self.assertEqual(result.quantity_billed, Decimal("36"))
#         self.assertEqual(result.packs_billed, Decimal("1.125"))
#         self.assertEqual(result.reimbursement_pence, Decimal("108"))
#         self.assertEqual(result.pricing_basis, "dt")

#     def test_special_container_0001_rounds_up_to_whole_pack(self):
#         result = estimate_reimbursement_for_candidate(
#             prescribed_qty=36,
#             pack_size=32,
#             pack_price_pence=96,
#             spec_contcd="0001",
#         )

#         self.assertEqual(result.calculation_mode, "whole_pack")
#         self.assertEqual(result.assumption_level, "exact")
#         self.assertEqual(result.packs_billed, Decimal("2"))
#         self.assertEqual(result.quantity_billed, Decimal("64"))
#         self.assertEqual(result.reimbursement_pence, Decimal("192"))

#     def test_special_container_0001_exact_multiple_does_not_overround(self):
#         result = estimate_reimbursement_for_candidate(
#             prescribed_qty=64,
#             pack_size=32,
#             pack_price_pence=96,
#             spec_contcd="0001",
#         )

#         self.assertEqual(result.packs_billed, Decimal("2"))
#         self.assertEqual(result.quantity_billed, Decimal("64"))
#         self.assertEqual(result.reimbursement_pence, Decimal("192"))

#     def test_special_container_0002_uses_conservative_fallback(self):
#         result = estimate_reimbursement_for_candidate(
#             prescribed_qty=36,
#             pack_size=32,
#             pack_price_pence=96,
#             spec_contcd="0002",
#         )

#         self.assertEqual(result.calculation_mode, "subpack_fallback_whole_pack")
#         self.assertEqual(result.assumption_level, "inferred")
#         self.assertEqual(result.packs_billed, Decimal("2"))
#         self.assertEqual(result.quantity_billed, Decimal("64"))
#         self.assertEqual(result.reimbursement_pence, Decimal("192"))

#     def test_accepts_string_inputs(self):
#         result = estimate_reimbursement_for_candidate(
#             prescribed_qty="100",
#             pack_size="100",
#             pack_price_pence="195",
#             spec_contcd=None,
#         )

#         self.assertEqual(result.unit_price_pence, Decimal("1.95"))
#         self.assertEqual(result.reimbursement_pence, Decimal("195"))

#     def test_zero_quantity_raises(self):
#         with self.assertRaises(ValueError):
#             estimate_reimbursement_for_candidate(
#                 prescribed_qty=0,
#                 pack_size=32,
#                 pack_price_pence=96,
#             )

#     def test_negative_quantity_raises(self):
#         with self.assertRaises(ValueError):
#             estimate_reimbursement_for_candidate(
#                 prescribed_qty=-1,
#                 pack_size=32,
#                 pack_price_pence=96,
#             )

#     def test_zero_pack_size_raises(self):
#         with self.assertRaises(ValueError):
#             estimate_reimbursement_for_candidate(
#                 prescribed_qty=36,
#                 pack_size=0,
#                 pack_price_pence=96,
#             )

#     def test_negative_pack_price_raises(self):
#         with self.assertRaises(ValueError):
#             estimate_reimbursement_for_candidate(
#                 prescribed_qty=36,
#                 pack_size=32,
#                 pack_price_pence=-1,
#             )

# paracetamol hypothesis where packed dispensed isn't in part VIII of the DT

    # def test_paracetamol_hypothesis_100_pack_unit_pricing(self):
    #     result = estimate_reimbursement_for_candidate(
    #         prescribed_qty=36,
    #         pack_size=100,
    #         pack_price_pence=195,
    #         spec_contcd=None,
    #     )

    #     self.assertEqual(result.calculation_mode, "unit")
    #     self.assertEqual(result.assumption_level, "exact")
    #     self.assertEqual(result.unit_price_pence, Decimal("1.95"))
    #     self.assertEqual(result.quantity_billed, Decimal("36"))
    #     self.assertEqual(result.packs_billed, Decimal("0.36"))
    #     self.assertEqual(result.reimbursement_pence, Decimal("70.20"))

#same test as above but this time with a special container
    # def test_paracetamol_hypothesis_100_pack_whole_pack_special_container(self):
    #     result = estimate_reimbursement_for_candidate(
    #         prescribed_qty=36,
    #         pack_size=100,
    #         pack_price_pence=195,
    #         spec_contcd="0001",
    #     )

    #     self.assertEqual(result.calculation_mode, "whole_pack")
    #     self.assertEqual(result.packs_billed, Decimal("1"))
    #     self.assertEqual(result.quantity_billed, Decimal("100"))
    #     self.assertEqual(result.reimbursement_pence, Decimal("195"))


#proves pack selection can dierctly influence reimbursement outcome and effect profitability

    # def test_different_pack_candidates_produce_different_reimbursement(self):
    #     result_32 = estimate_reimbursement_for_candidate(
    #         prescribed_qty=36,
    #         pack_size=32,
    #         pack_price_pence=96,
    #         spec_contcd=None,
    #     )

    #     result_100 = estimate_reimbursement_for_candidate(
    #         prescribed_qty=36,
    #         pack_size=100,
    #         pack_price_pence=195,
    #         spec_contcd=None,
    #     )

    #     self.assertEqual(result_32.reimbursement_pence, Decimal("108"))
    #     self.assertEqual(result_100.reimbursement_pence, Decimal("70.20"))
    #     self.assertGreater(result_32.reimbursement_pence, result_100.reimbursement_pence)

#Test pack evaluation to determine best pack for profitability calculation
    # def test_evaluate_candidate_pack_returns_viable_result(self):
    #     result = evaluate_candidate_pack(
    #         CandidatePackInput(
    #             vppid="vpp1",
    #             appid="app1",
    #             prescribed_qty=36,
    #             pack_size=Decimal("100"),
    #             pack_price_pence=Decimal("195"),
    #             spec_contcd=None,
    #             pricing_basis="dt",
    #         )
    #     )

    #     self.assertTrue(result.is_viable)
    #     self.assertIsNone(result.rejection_reason)
    #     self.assertIsNotNone(result.reimbursement)
    #     self.assertEqual(result.reimbursement.reimbursement_pence, Decimal("70.20"))

    # def test_evaluate_candidate_pack_rejects_missing_pack_size(self):
    #     result = evaluate_candidate_pack(
    #         CandidatePackInput(
    #             vppid="vpp1",
    #             appid="app1",
    #             prescribed_qty=36,
    #             pack_size=None,
    #             pack_price_pence=Decimal("195"),
    #             spec_contcd=None,
    #             pricing_basis="dt",
    #         )
    #     )

    #     self.assertFalse(result.is_viable)
    #     self.assertEqual(result.rejection_reason, "missing_pack_size")
    #     self.assertIsNone(result.reimbursement)

    # def test_evaluate_candidate_pack_rejects_missing_pack_price(self):
    #     result = evaluate_candidate_pack(
    #         CandidatePackInput(
    #             vppid="vpp1",
    #             appid="app1",
    #             prescribed_qty=36,
    #             pack_size=Decimal("100"),
    #             pack_price_pence=None,
    #             spec_contcd=None,
    #             pricing_basis="dt",
    #         )
    #     )

    #     self.assertFalse(result.is_viable)
    #     self.assertEqual(result.rejection_reason, "missing_pack_price")
    #     self.assertIsNone(result.reimbursement)

    # def test_evaluate_candidate_pack_handles_special_container(self):
    #     result = evaluate_candidate_pack(
    #         CandidatePackInput(
    #             vppid="vpp1",
    #             appid="app1",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=Decimal("96"),
    #             spec_contcd="0001",
    #             pricing_basis="dt",
    #         )
    #     )

    #     self.assertTrue(result.is_viable)
    #     self.assertEqual(result.reimbursement.calculation_mode, "whole_pack")
    #     self.assertEqual(result.reimbursement.reimbursement_pence, Decimal("192"))


# test logic for selecting the best pack for price calculation

    # def test_evaluate_candidate_packs_returns_all_results(self):
    #     candidates = [
    #         CandidatePackInput(
    #             vppid="vpp32",
    #             appid="app32",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=Decimal("96"),
    #         ),
    #         CandidatePackInput(
    #             vppid="vpp100",
    #             appid="app100",
    #             prescribed_qty=36,
    #             pack_size=Decimal("100"),
    #             pack_price_pence=Decimal("195"),
    #         ),
    #     ]

    #     results = evaluate_candidate_packs(candidates)

    #     self.assertEqual(len(results), 2)
    #     self.assertTrue(all(r.is_viable for r in results))

    # def test_select_best_candidate_lowest_reimbursement(self):
    #     candidates = [
    #         CandidatePackInput(
    #             vppid="vpp32",
    #             appid="app32",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=Decimal("96"),
    #         ),
    #         CandidatePackInput(
    #             vppid="vpp100",
    #             appid="app100",
    #             prescribed_qty=36,
    #             pack_size=Decimal("100"),
    #             pack_price_pence=Decimal("195"),
    #         ),
    #     ]

    #     evaluations = evaluate_candidate_packs(candidates)
    #     result = select_best_candidate(evaluations, strategy="lowest_reimbursement")

    #     self.assertIsNotNone(result.selected)
    #     self.assertEqual(result.selected.vppid, "vpp100")
    #     self.assertEqual(
    #         result.selected.reimbursement.reimbursement_pence,
    #         Decimal("70.20"),
    #     )

    # def test_select_best_candidate_highest_reimbursement(self):
    #     candidates = [
    #         CandidatePackInput(
    #             vppid="vpp32",
    #             appid="app32",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=Decimal("96"),
    #         ),
    #         CandidatePackInput(
    #             vppid="vpp100",
    #             appid="app100",
    #             prescribed_qty=36,
    #             pack_size=Decimal("100"),
    #             pack_price_pence=Decimal("195"),
    #         ),
    #     ]

    #     evaluations = evaluate_candidate_packs(candidates)
    #     result = select_best_candidate(evaluations, strategy="highest_reimbursement")

    #     self.assertIsNotNone(result.selected)
    #     self.assertEqual(result.selected.vppid, "vpp32")
    #     self.assertEqual(
    #         result.selected.reimbursement.reimbursement_pence,
    #         Decimal("108"),
    #     )

    # def test_select_best_candidate_most_likely_prefers_lower_overage(self):
    #     candidates = [
    #         CandidatePackInput(
    #             vppid="vpp32",
    #             appid="app32",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=Decimal("96"),
    #             spec_contcd="0001",
    #         ),
    #         CandidatePackInput(
    #             vppid="vpp40",
    #             appid="app40",
    #             prescribed_qty=36,
    #             pack_size=Decimal("40"),
    #             pack_price_pence=Decimal("120"),
    #             spec_contcd="0001",
    #         ),
    #     ]

    #     evaluations = evaluate_candidate_packs(candidates)
    #     result = select_best_candidate(evaluations, strategy="most_likely")

    #     self.assertIsNotNone(result.selected)
    #     self.assertEqual(result.selected.vppid, "vpp40")
    #     self.assertEqual(
    #         result.selected.reimbursement.quantity_billed,
    #         Decimal("40"),
    #     )

    # def test_select_best_candidate_returns_none_when_no_viable_candidates(self):
    #     candidates = [
    #         CandidatePackInput(
    #             vppid="vpp1",
    #             appid="app1",
    #             prescribed_qty=36,
    #             pack_size=None,
    #             pack_price_pence=Decimal("96"),
    #         ),
    #         CandidatePackInput(
    #             vppid="vpp2",
    #             appid="app2",
    #             prescribed_qty=36,
    #             pack_size=Decimal("32"),
    #             pack_price_pence=None,
    #         ),
    #     ]

    #     evaluations = evaluate_candidate_packs(candidates)
    #     result = select_best_candidate(evaluations, strategy="most_likely")

    #     self.assertIsNone(result.selected)
    #     self.assertEqual(len(result.viable_candidates), 0)
    #     self.assertEqual(len(result.rejected_candidates), 2)

# This test is here for information and must be run in shell not from the command line
# from datetime import date
# from profitability.services.reimbursement_runner import evaluate_vppid_reimbursement

# result = evaluate_vppid_reimbursement(
#     vppid="1251111000001105",
#     prescribed_qty=100,
#     month=date(2026, 1, 1),
# )

# print(result["selection"].selected)
# print(result["selection"].notes)