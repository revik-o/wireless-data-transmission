import unittest

from sample_statistics import median, ninetieth_percentile, percentile_by_nearest_rank


class SampleStatisticsTest(unittest.TestCase):
    def test_the_median_of_an_odd_count_is_the_middle_value(self):
        self.assertEqual(median([9, 1, 5]), 5)

    def test_the_median_of_an_even_count_is_the_mean_of_the_middle_pair(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_the_ninetieth_percentile_of_twenty_samples_is_the_eighteenth(self):
        samples = list(range(1, 21))

        self.assertEqual(ninetieth_percentile(samples), 18)

    def test_the_ninetieth_percentile_of_one_sample_is_that_sample(self):
        self.assertEqual(ninetieth_percentile([7]), 7)

    def test_the_ninetieth_percentile_of_five_samples_is_the_largest(self):
        self.assertEqual(ninetieth_percentile([5, 4, 3, 2, 1]), 5)

    def test_an_unordered_input_is_sorted_first_and_left_unchanged(self):
        samples = [30, 10, 20]

        self.assertEqual(percentile_by_nearest_rank(samples, 50), 20)
        self.assertEqual(samples, [30, 10, 20])

    def test_a_hundredth_percentile_is_the_maximum(self):
        self.assertEqual(percentile_by_nearest_rank([1, 9, 4], 100), 9)

    def test_no_samples_are_refused(self):
        with self.assertRaises(ValueError):
            median([])
        with self.assertRaises(ValueError):
            ninetieth_percentile([])

    def test_a_percentile_outside_the_range_is_refused(self):
        with self.assertRaises(ValueError):
            percentile_by_nearest_rank([1], 0)
        with self.assertRaises(ValueError):
            percentile_by_nearest_rank([1], 101)


if __name__ == "__main__":
    unittest.main()
