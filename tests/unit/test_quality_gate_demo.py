import unittest


class TestQualityGateDemo(unittest.TestCase):

    def test_intentional_failure(self):
        self.assertEqual(
            1, 2,
            "Fallo intencional para demostrar la puerta de calidad"
        )


if __name__ == "__main__":
    unittest.main()