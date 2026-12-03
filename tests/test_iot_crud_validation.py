import unittest
from agrodecide.iot_crud import number, timestamp, fields, ROUTE
from agrodecide.dominio import ErrorAPI
class TestIoTValidation(unittest.TestCase):
    def test_range(self): self.assertEqual(number('35.5',0,100),__import__('decimal').Decimal('35.5'))
    def test_invalid_range(self):
        for v in [-1,101,'NaN',True]:
            with self.assertRaises(ErrorAPI): number(v,0,100)
    def test_timezone(self):
        self.assertIsNotNone(timestamp('2026-12-02T12:00:00Z').tzinfo)
        with self.assertRaises(ErrorAPI): timestamp('2026-12-02T12:00:00')
    def test_extra_fields(self):
        with self.assertRaises(ErrorAPI): fields({'depth_cm':20,'farm_id':9},['depth_cm'])
    def test_routes(self):
        self.assertIsNotNone(ROUTE.fullmatch('/api/v2/farms/6/deployments/3/observations/2'))
        self.assertIsNone(ROUTE.fullmatch('/api/v2/farms/0/deployments/3'))
