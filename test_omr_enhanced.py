import unittest

class TestOMRProcessor(unittest.TestCase):

    def test_process_single_choice(self):
        result = omr_processor.process(['A', 'B', 'C', 'D', 'E'], 'A')
        self.assertEqual(result, 'A')

    def test_process_multiple_choices(self):
        result = omr_processor.process(['A', 'B', 'C', 'D', 'E'], ['A', 'C'])
        self.assertIn(result, ['A', 'C'])

    def test_process_invalid_choice(self):
        with self.assertRaises(ValueError):
            omr_processor.process(['A', 'B', 'C', 'D', 'E'], 'F')

    def test_process_empty_choices(self):
        result = omr_processor.process(['A', 'B', 'C', 'D', 'E'], None)
        self.assertIsNone(result)

    def test_process_boundary_conditions(self):
        result = omr_processor.process(['A', 'B', 'C', 'D', 'E'], 'B')
        self.assertEqual(result, 'B')
        result = omr_processor.process(['A', 'B', 'C', 'D', 'E'], 'E')
        self.assertEqual(result, 'E')

if __name__ == '__main__':
    unittest.main()