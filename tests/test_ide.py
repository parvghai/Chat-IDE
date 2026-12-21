import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import unittest
import tempfile
from unittest.mock import patch
from main import *

app = create()


class Tests(unittest.TestCase):
    def test_quota(self):
        limits = {"primary":dict(usedPercent=40,resetsAt=time.time()+300),"credits":{"hasCredits":False}}
        self.assertTrue(ai.eligible(limits))
        for restricted in [{}, dict(limits,credits={}), dict(limits,credits={"hasCredits":True}),
                           dict(limits,secondary={"usedPercent":90,"resetsAt":time.time()+300}),
                           dict(limits,spendControlReached=True)]:
            self.assertFalse(ai.eligible(restricted))

    def test_profile_isolation(self):
        inherited = dict(CODEX_HOME="shared", OPENAI_API_KEY="dummy", CODEX_API_KEY="dummy", CHATGPT_ACCESS_TOKEN="dummy")
        with patch.dict(os.environ,inherited):
            env = ai.codex_environment()
            self.assertEqual(env["CODEX_HOME"],str(Path.home()/".codex"))
            for name in set(inherited)-{"CODEX_HOME"}:
                self.assertNotIn(name,env)

    def test_no_codex_until_opt_in(self):
        with patch("providers.Codex") as client, patch("providers.models",return_value=["local"]):
            w = Window()
            deadline = time.monotonic()+3
            while w.checking and time.monotonic()<deadline:
                app.processEvents()
            self.assertEqual(w.locals,["local"])
            self.assertFalse(w.cloud)
            client.assert_not_called()
            w.close()

    def test_wrong_auth_type(self):
        client = ai.Codex()
        for account in [None,{"type":"apiKey"}]:
            with patch.object(client,"call",return_value={"account":account}):
                with self.assertRaises(RuntimeError):
                    client.limits()

    def test_route(self):
        for strategy,task,expected in [("Balanced","Review code","ChatGPT"),
                                       ("Economy","Review code","Local"),("Quality","help","ChatGPT"),
                                       ("Balanced","add 1","Local")]:
            self.assertEqual(ai.route("Auto",strategy,task,["qwen"],["gpt"])[0],expected)
        with self.assertRaises(ValueError):
            ai.route("gpt","Quality","hello",["qwen"],[])

    def test_edit(self):
        w = Window(False,example=True)
        w.warn = lambda e:self.fail(str(e))
        w.locals = ["fake"]
        self.assertFalse(w.allow.isChecked())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"abc.py"
            path.write_text("#Prompt hello\n")
            w.open_file(path)
            e = w.editor()
            def generate(model,prompt,emit,stop):
                emit("print(1)")
                return 12,3
            with patch.object(ai,"ollama",generate):
                w.ask("hello","Inline",0,13)
                limit = time.monotonic()+3
                while w.busy and time.monotonic()<limit:
                    app.processEvents()
                self.assertTrue(w.pending)
                self.assertFalse(w.save())
                self.assertEqual(w.preview.toPlainText(),"print(1)\n")
                w.resolve(True)
                self.assertEqual(path.read_text(),"#Prompt hello\n")
                self.assertTrue(w.save())
                self.assertEqual(path.read_text(),"print(1)\n")
                e.undo()
                self.assertEqual(e.toPlainText(),"#Prompt hello\n")
                e.redo()
                w.close()
