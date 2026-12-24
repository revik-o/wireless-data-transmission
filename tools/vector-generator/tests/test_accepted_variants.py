import unittest

from reliability_documents import walk_sequence
from schema_validator import SchemaLibrary
from tests.accepted_variants import ACCEPTED_VARIANTS, REFUSED_VARIANTS, REJECTED_AFTER_THE_RESTART, added, emptied_batch_whose_flush_fails_for_the_write
from tests.demand_defects import replace_outputs, step_positions
from tests.test_reliability_fields import field_problems
from tests.test_report_checks import SCHEMAS
from transition_tables import load_tables
from transition_walker import WalkViolation


class AcceptedVariantTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = load_tables()
        cls.library = SchemaLibrary(SCHEMAS)

    def test_each_correct_variant_is_accepted(self):
        for variant_of in ACCEPTED_VARIANTS:
            with self.subTest(variant=variant_of.__name__):
                builder = variant_of()

                walk_sequence(self.library, self.tables, builder)

                self.assertEqual([], field_problems(builder))

    def test_each_wrong_version_of_a_variant_is_refused(self):
        for variant_of, kind_of_input, occurrence, wrong_outputs, message in REFUSED_VARIANTS:
            with self.subTest(variant=variant_of.__name__):
                builder = variant_of()
                position = step_positions(builder, kind_of_input)[occurrence]
                replace_outputs(builder, kind_of_input, occurrence, wrong_outputs(builder.steps[position]["expectedOutputs"]))

                with self.assertRaisesRegex(WalkViolation, message):
                    walk_sequence(self.library, self.tables, builder)

    def test_a_rejection_of_a_chunk_of_an_emptied_batch_is_reported_by_the_fields(self):
        builder = emptied_batch_whose_flush_fails_for_the_write()
        position = step_positions(builder, "filesFlushed")[-1]
        replace_outputs(builder, "filesFlushed", -1, added(*REJECTED_AFTER_THE_RESTART)(builder.steps[position]["expectedOutputs"]))

        self.assertRegex(" ".join(field_problems(builder)), "chunkRejection chunks of the failed flush")
