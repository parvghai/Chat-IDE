import unittest
from inventory import Product
from report import low_stock


class InventoryTests(unittest.TestCase):
    def test_limit(self):
        items = [Product("Pen", 4), Product("Paper", 5)]
        self.assertEqual(low_stock(items), items[:1])


if __name__ == "__main__":
    unittest.main()
