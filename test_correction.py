import threading
import unittest
from unittest.mock import patch
from correction import run_tests
from orchestrator import Team, orchestrate

SOURCE = "def at_limit(n):\n    return n <= 5\n"
FIXED = SOURCE.replace("<=", "<")
TEST = """import unittest
from report import at_limit
class Bounds(unittest.TestCase):
    def test_limit(self):
        self.assertFalse(at_limit(5))
"""
FILES = {"report.py":SOURCE,"test_report.py":TEST}


class CorrectionTests(unittest.TestCase):
    def run_loop(self, reviewer, coder, check_first=True, retries=2):
        self.events = []
        self.stop = threading.Event()
        with patch("providers.Codex"),patch("providers.chatgpt",side_effect=reviewer),patch("providers.ollama",side_effect=coder):
            return orchestrate(Team("local","cloud",False,retries,check_first),"Fix boundary",
                               FILES.copy(),self.stop,self.events.append)

    def test_limit_even_if_reviewer_says_ok(self):
        def review(model,prompt,emit,stop,session):
            emit("OK")
            return (1,1)
        def fix(model,prompt,emit,stop):
            self.assertIn("AssertionError",prompt)
            emit(SOURCE)
            return (1,1)
        with self.assertRaisesRegex(RuntimeError,"after 2 correction"):
            self.run_loop(review,fix)
        starts = [stage for kind,stage,_,_ in self.events if kind=="start"]
        self.assertEqual(starts,["Tests","Review","Fix"]*2+["Tests","Review"])
        self.assertTrue(all(path=="report.py" for _,s,path,_ in self.events if s=="Fix"))

    def test_generate_repair_and_review(self):
        def review(model,prompt,emit,stop,session):
            emit("report.py: change <= to <" if "AssertionError" in prompt else "OK")
            return (1,1)
        def fix(model,prompt,emit,stop):
            if "Reviewer:" in prompt:
                self.assertIn("change <= to <",prompt)
                emit(FIXED)
            else:
                emit(SOURCE)
            return (1,1)
        result,_ = self.run_loop(review,fix,False)
        self.assertEqual(result,{"report.py":FIXED})
        self.assertEqual(FILES["report.py"],SOURCE)

    def test_passing_tests_cannot_override_review(self):
        def review(model,prompt,emit,stop,session):
            emit("report.py: rejected")
            return (1,1)
        def fix(model,prompt,emit,stop):
            emit(FIXED)
            return (1,1)
        with self.assertRaisesRegex(RuntimeError,"after 1 correction"):
            self.run_loop(review,fix,retries=1)
        self.assertTrue(any(event[:2]==("done","Tests") for event in self.events))

    def test_empty_suite(self):
        with self.assertRaisesRegex(ValueError,"No runnable"):
            run_tests({"test_none.py":"pass"},threading.Event())

    def test_timeout(self):
        with self.assertRaises(TimeoutError):
            run_tests({"test_slow.py":"import time; time.sleep(10)"},threading.Event(),timeout=.15)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            self.run_loop(None,None,retries=4)

    def test_quota_failure(self):
        with self.assertRaisesRegex(RuntimeError,"Blocked"):
            self.run_loop(RuntimeError("Blocked"),None)
        self.assertFalse(any(stage=="Fix" for _,stage,_,_ in self.events))
