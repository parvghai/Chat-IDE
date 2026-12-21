"""Offline regressions for the eight v0.5.0 audit findings."""
import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, Mock

from PySide6.QtWidgets import QMessageBox, QFileDialog
import providers as ai
from assistance import parse_line, safe_fix
from main import Window, create
from orchestrator import Team

app=create()


class RegressionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.w=w=Window(False)
        self.addCleanup(self.cleanup)
        w.refresh=lambda:None
        w.session_file=self.root/"session.json"
        w.enter_project(self.root)
        self.path=self.root/"script.py"
        self.path.write_text("x = 1\n")
        w.open_file(self.path)
        w.show()
        app.processEvents()

    def cleanup(self):
        for e in self.w.all_editors():
            e.document().setModified(False)
        self.w.close()

    def wait(self,condition):
        end=time.monotonic()+5
        while not condition():
            app.processEvents()
            time.sleep(.01)
            self.assertLess(time.monotonic(),end)

    def test_first_start_creates_private_home_and_reports_current_version(self):
        home=self.root/".codex"
        self.assertFalse(home.exists())
        with patch.object(Path,"home",return_value=self.root), \
             patch.dict(os.environ,{"CODEX_HOME":"other","OPENAI_API_KEY":"fake"}), \
             patch.object(ai,"codex_exe",return_value="codex.exe"), \
             patch.object(ai.subprocess,"Popen") as start, \
             patch.object(ai.Codex,"call") as call, patch.object(ai.Codex,"read"):
            def launch(*args,env,**kwargs):
                self.assertTrue(home.is_dir())
                self.assertEqual(env["CODEX_HOME"],str(home))
                self.assertNotIn("OPENAI_API_KEY",env)
                return Mock()
            start.side_effect=launch
            for _ in range(2):
                with ai.Codex():
                    pass
                self.assertEqual(call.call_args.args[1]["clientInfo"]["version"],ai.APP_VERSION)
                self.assertEqual(self.w.windowTitle(),"Chat-IDE "+ai.APP_VERSION)
                (home/"sentinel").write_text("keep")
            self.assertEqual((home/"sentinel").read_text(),"keep")

    def test_home_conflict_fails_closed(self):
        (self.root/".codex").write_text("keep")
        with patch.object(Path,"home",return_value=self.root), \
             patch.object(ai,"codex_exe",return_value="codex.exe"), \
             patch.object(ai.subprocess,"Popen") as start:
            with self.assertRaisesRegex(RuntimeError,"Codex folder"):
                with ai.Codex():
                    pass
            start.assert_not_called()
        self.assertEqual((self.root/".codex").read_text(),"keep")

    def test_disconnect_prevents_later_team_review(self):
        w=self.w
        coding=threading.Event()
        resume=threading.Event()
        def local(name,prompt,emit,stop):
            coding.set()
            resume.wait(4)
            emit("x = 2")
            return 1,1
        def cloud(name,prompt,emit,stop,session):
            emit("OK")
            return 1,1
        with patch("providers.Codex"),patch("providers.chatgpt",side_effect=cloud) as calls, \
             patch("providers.ollama",local),patch("team_ui.review_dialog") as review:
            w.set_cloud(True)
            w.cloud=["cloud"]
            w.team_run("change",Team("local","cloud"),{"script.py":w.editor()})
            self.wait(coding.is_set)
            w.login_btn.click()
            resume.set()
            self.wait(lambda:not w.busy)
            self.assertFalse(w.allow.isChecked())
            self.assertTrue(w.stop.is_set())
            self.assertEqual(calls.call_count,1)
            review.assert_not_called()
            self.assertEqual(w.editor().toPlainText(),"x = 1\n")
            self.assertFalse(w.editor().isReadOnly())

    def test_close_retires_pending_model_refresh(self):
        w=self.w
        del w.refresh
        started=threading.Event()
        finish=threading.Event()
        workers=[]
        def delayed():
            workers.append(threading.current_thread())
            started.set()
            finish.wait(4)
            return ["late"]
        with patch("providers.models",delayed):
            w.refresh()
            self.wait(started.is_set)
            self.assertTrue(w.close())
            finish.set()
            workers[0].join(3)
            app.processEvents()
            self.assertFalse(workers[0].is_alive())
            self.assertNotIn("late",w.locals)
            w.refresh()
            self.assertEqual(len(workers),1)

    def test_revoked_after_thread_creation_blocks_turn(self):
        stop=threading.Event()
        client=Mock()
        client.catalog.return_value=["model"]
        def revoke(*args):
            stop.set()
            return {"thread":{"id":"example"}}
        client.call.side_effect=revoke
        with patch("providers.eligible",return_value=True),self.assertRaises(InterruptedError):
            ai.chatgpt("model","example",lambda text:None,stop,client)
        self.assertEqual(client.call.call_count,1)
        self.assertEqual(client.call.call_args.args[0],"thread/start")

    def test_disconnect_does_not_cancel_local_work(self):
        w=self.w
        w.set_cloud(True)
        w.locals=["local"]
        w.populate()
        w.models.setCurrentText("local")
        resume=threading.Event()
        def local(name,prompt,emit,stop):
            resume.wait(4)
            emit("local")
            return 1,1
        with patch("providers.ollama",local),patch("providers.chatgpt") as cloud:
            w.ask("demo","Ask")
            w.login_btn.click()
            resume.set()
            self.wait(lambda:not w.busy)
            self.assertFalse(w.stop.is_set())
            self.assertEqual(w.response,"local")
            cloud.assert_not_called()

    def test_line_response_contract_and_provider_label(self):
        w=self.w
        w.locals=["qwen"]
        w.populate()
        w.editor().setPlainText("prnit(42)")
        def local(name,prompt,emit,stop,*,single_line):
            if single_line:
                emit(json.dumps({"line":"print(42)"}))
            return 1,1
        with patch("providers.ollama",local),patch("providers.chatgpt") as cloud:
            w.assist.request(True)
            self.wait(lambda:w.assist.current is None)
            self.assertTrue(w.editor().has_hint)
            self.assertIn("Local",w.hint_provider.text())
            cloud.assert_not_called()
        w.assist.cancel()
        w.set_cloud(True)
        w.cloud=["codex"]
        w.populate()
        w.models.setCurrentText("codex")
        def cloud(name,prompt,emit,stop):
            emit(json.dumps({"line":"print(42)"}))
            return 1,1
        with patch("providers.chatgpt",cloud):
            w.assist.request(True)
            self.wait(lambda:w.assist.current is None)
            self.assertIn("Codex",w.hint_provider.text())

    def test_format_only_applies_to_line_requests(self):
        import io
        def reply(*args):
            return io.BytesIO(b'{"done":true,"message":{"content":"OK"}}\n')
        with patch("providers.models",return_value=["local"]),patch("providers.local",side_effect=reply) as post:
            for single in [True,False]:
                ai.ollama("local","test",lambda _:None,threading.Event(),single_line=single)
                body=post.call_args.args[1]
                if single:
                    self.assertEqual(body["format"]["required"],["line"])
                    self.assertFalse(body["format"]["additionalProperties"])
                else:
                    self.assertNotIn("format",body)

    def test_recover_only_unambiguous_single_line_outputs(self):
        fence=chr(96)*3
        reply='Explanation\n'+fence+'json\n{"line":"print(42)"}\n'+fence
        self.assertEqual(parse_line(reply,"prnit(42)",True),"print(42)")
        self.assertIsNone(parse_line(reply+reply,"prnit(42)",True))
        self.assertIsNone(parse_line("not json","print(42",True))
        echo=json.dumps({"line":"if True:\n    pass"})
        self.assertEqual(parse_line(echo,"if True",True,"    pass"),"if True:")
        self.assertIsNone(parse_line(echo,"if True",True,"    other()"))
        self.assertFalse(safe_fix("prnit(42)",0,"print(42)"))
        self.assertTrue(safe_fix("if True\n    pass",0,"if True:"))

    def test_project_change_resets_input_and_undo(self):
        w=self.w
        w.compose.insertPlainText("private draft")
        w.cmd.insert("echo original")
        w.query.insert("private search")
        other=self.root/"other"
        other.mkdir()
        w.enter_project(other)
        for widget in (w.compose,w.cmd,w.query):
            widget.undo()
        self.assertEqual((w.compose.toPlainText(),w.cmd.text(),w.query.text()),("","",""))

    def test_cancel_after_discard_keeps_all_tabs_and_drafts(self):
        w=self.w
        for text in ("first","second"):
            w.new()
            w.editor().insertPlainText(text)
        w.cmd.setText("echo keep")
        original=w.all_editors()
        with patch.object(QMessageBox,"question",side_effect=[QMessageBox.Discard,QMessageBox.Cancel]):
            w.show_home()
        self.assertTrue(w.in_project)
        self.assertEqual(w.all_editors(),original)
        self.assertIs(w.editor(),original[-1])
        self.assertEqual(original[1].toPlainText(),"first")
        self.assertTrue(original[1].document().isModified())
        self.assertEqual(w.cmd.text(),"echo keep")

    def test_cancel_save_dialog_keeps_window_intact(self):
        w=self.w
        w.new()
        w.editor().insertPlainText("pending")
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Save), \
             patch.object(QFileDialog,"getSaveFileName",return_value=("","")):
            self.assertFalse(w.close())
        self.assertEqual(w.tabs.count(),2)
        self.assertEqual(w.editor().toPlainText(),"pending")

    def test_snapshot_after_save_as_on_switch(self):
        w=self.w
        w.new()
        w.new()
        w.editor().insertPlainText("saved = 42")
        dest=self.root/"new.py"
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Save), \
             patch.object(QFileDialog,"getSaveFileName",return_value=(str(dest),"")):
            w.show_home()
        self.assertEqual(dest.read_text(),"saved = 42")
        state=json.loads(w.session_file.read_text())["projects"][str(self.root)]
        self.assertEqual(state["active"],1)
        w.enter_project(self.root)
        self.assertEqual(w.editor().path,dest)
        self.assertEqual(w.editor().toPlainText(),"saved = 42")
