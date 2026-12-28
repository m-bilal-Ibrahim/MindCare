from django.test import SimpleTestCase, override_settings

from core.privacy import age_band, k_anonymous, small_count


class PrivacyTests(SimpleTestCase):
    def test_small_counts(self):
        self.assertEqual([small_count(n) for n in (0, 1, 4, 5)], [0, "<5", "<5", 5])
        with override_settings(ADMIN_SUPPRESS_SMALL_COUNTS=False):
            self.assertEqual(small_count(1), 1)

    def test_age_bands(self):
        self.assertEqual(
            [age_band(a) for a in (18, 24, 25, 49)],
            ["18-24", "18-24", "25-34", "45-49"],
        )

    def test_k_counts_people_not_rows(self):
        rows = [("a", 1)] * 9 + [("b", person) for person in range(5)]
        kept = k_anonymous(rows, key=lambda r: r[0], person=lambda r: r[1])
        self.assertEqual({r[0] for r in kept}, {"b"})
