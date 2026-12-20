"""Live bounded test on a synthetic boundary error. No project changes."""
import ast
import json
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch

import correction
from live_team_check import check, event, log, base, team
from orchestrator import Team, orchestrate

expected = """from inventory import Product, stock

LOW_STOCK = 5


def low_stock(items: list[Product]):
    return [
        item for item in items
        if item.quantity < LOW_STOCK
    ]


def print_report(items):
    for item in low_stock(items):
        print(item.name, item.quantity)


if __name__ == "__main__":
    print_report(stock)
"""
broken = expected.replace("quantity < LOW_STOCK", "quantity <= LOW_STOCK")
tests = """import unittest
from inventory import Product
from report import low_stock


class InventoryTests(unittest.TestCase):
    def test_at_limit(self):
        self.assertEqual(low_stock([Product("Paper", 5)]), [])

    def test_below(self):
        items = [Product("Pen", 4)]
        self.assertEqual(low_stock(items), items)

    def test_above(self):
        self.assertEqual(low_stock([Product("Desk", 6)]), [])
"""
inventory = """from dataclasses import dataclass

@dataclass
class Product:
    name: str
    quantity: int

stock = [Product("Keyboard", 3), Product("Mouse", 12), Product("Monitor", 2)]
"""
originals = {"report.py":broken,"inventory.py":inventory,"test_report.py":tests}
runner = correction.run_tests


def guarded(snapshot,stop):
    # This project-specific check limits execution in the live test to the
    # fixture or the expected comparison change. Never inject a correction.
    if snapshot["test_report.py"]!=tests or snapshot["inventory.py"]!=inventory:
        raise ValueError("Unexpected change outside report.py")
    if ast.dump(ast.parse(snapshot["report.py"])) not in [ast.dump(ast.parse(t)) for t in (broken,expected)]:
        raise ValueError("Unexpected generated code, execution skipped")
    return runner(snapshot,stop)


if __name__=="__main__":
    dest = Path(tempfile.mkdtemp(prefix="repair-check-",dir=base))
    print(dest,flush=True)
    before = check()
    job = Team(team.local,team.cloud,retries=2,check_first=True)
    (dest/"before.txt").write_text(broken)
    try:
        with patch.object(correction,"run_tests",guarded):
            result,notes = orchestrate(job,
                "Fix the boundary bug in report.py. Only products with quantity strictly less than LOW_STOCK should be listed. Keep all other code unchanged.",
                originals,threading.Event(),event)
        for name,text in (result|{"test_report.py":tests}).items():
            (dest/name).write_text(text,encoding="utf-8")
        assert any(e[1:3]==("failed","Tests") for e in log)
        assert any(e[1:3]==("done","Fix") for e in log)
        assert any(e[1:3]==("done","Tests") for e in log)
        print("Verified actual failure, repair and passing tests")
    finally:
        (dest/"events.json").write_text(json.dumps(log,indent=2),encoding="utf-8")
        check()
