import unittest

from audit_exact import confirm_result


def result(energy, days=1):
    return {"policies": {"eager": {"energy_ws": {"initial_ws": energy}, "counts": {"days": days}}}}


class ExactAuditTests(unittest.TestCase):
    def test_equal_number_representations_are_accepted(self):
        confirm_result(result(3), result("3/1"))
        confirm_result(result("1/3"), result("2/6"))

    def test_changed_amount_is_refused(self):
        with self.assertRaisesRegex(ValueError, "independent exact aggregate"):
            confirm_result(result("1/3"), result("333333/1000000"))

    def test_floats_and_bools_are_refused(self):
        for value in (3.0, True):
            with self.assertRaisesRegex(ValueError, "exact audited energy representation"):
                confirm_result(result(value), result(3))

    def test_count_encoding_stays_strict(self):
        with self.assertRaisesRegex(ValueError, "independent exact aggregate"):
            confirm_result(result(3, days="1"), result(3))


if __name__ == "__main__":
    unittest.main()
