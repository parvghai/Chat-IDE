import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import unittest
from unittest.mock import patch
import threading
import time
from main import Window, create
from orchestrator import Team, orchestrate
from team_ui import select_team, review_dialog
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QComboBox, QListWidget, QLabel

app = create()
files = {"a.py":"a = 1\n","b.py":"b = 1\n"}


class TeamTests(unittest.TestCase):
    def test_failed_repairs_leave_editor_unchanged(self):
        from test_correction import FILES, SOURCE
        w = Window(False,example=True)
        w.allow.setChecked(True)
        w.cloud = ["codex"]
        editors = {}
        for name,source in FILES.items():
            w.add_file(w.root/name,source)
            editors[name] = w.editor()
        def review(model,prompt,emit,stop,session):
            emit("report.py: still failing")
            return (1,1)
        def coder(model,prompt,emit,stop):
            emit(SOURCE)
            return (1,1)
        with patch("providers.Codex"),patch("providers.chatgpt",review),patch("providers.ollama",coder),patch("team_ui.review_dialog") as dialog:
            w.team_run("fix bug",Team("local","codex",retries=1,check_first=True),editors)
            deadline = time.monotonic()+8
            while w.busy and time.monotonic()<deadline:
                app.processEvents()
                time.sleep(.01)
            self.assertIn("Stopped after 1",w.trace.text())
            dialog.assert_not_called()
            for name,e in editors.items():
                self.assertEqual(e.toPlainText(),FILES[name])
                self.assertFalse(e.isReadOnly())
                self.assertFalse(e.document().isModified())
        w.close()

    def test_role_dialog(self):
        w = Window(False,example=True)
        w.locals,w.cloud = ["qwen"],["codex"]
        w.allow.setChecked(True)
        def choose():
            dialog = app.activeModalWidget()
            dialog.findChildren(QComboBox)[0].setCurrentIndex(2)
            choices = dialog.findChild(QListWidget)
            choices.item(0).setCheckState(Qt.Checked)
            self.notice = dialog.findChildren(QLabel)[-1].text()
            dialog.accept()
        QTimer.singleShot(0,choose)
        team,selected = select_team(w)
        self.assertEqual(team,Team("qwen","codex",True))
        self.assertEqual(len(selected),2)
        self.assertIn("2 Codex requests",self.notice)
        QTimer.singleShot(0,lambda:app.activeModalWidget().reject())
        self.assertFalse(review_dialog(w,files,files,{k:"OK" for k in files}))
        w.close()

    def test_overlap_both_assignments(self):
        for swap in [False,True]:
            gate = threading.Barrier(2,timeout=2)
            events = []
            def provider(is_cloud):
                def respond(name,prompt,emit,stop,**kwargs):
                    coding = "COMPLETE updated" in prompt
                    self.assertEqual(is_cloud,coding==swap)
                    if "updated Python file b.py" in prompt or "Review a.py" in prompt:
                        gate.wait()
                    if "Review b.py" in prompt:
                        self.assertIn("a = 2",prompt)
                        self.assertIn("b = 2",prompt)
                    emit(("a = 2" if "file a.py" in prompt else "b = 2") if coding else "OK")
                    return (1,2)
                return respond
            with patch("providers.Codex"),patch("providers.chatgpt",provider(True)),patch("providers.ollama",provider(False)):
                result,notes = orchestrate(Team("local","cloud",swap),"change",files,threading.Event(),events.append)
            self.assertEqual(result,{"a.py":"a = 2\n","b.py":"b = 2\n"})
            self.assertEqual(sum(event[0]=="usage" for event in events),5)

    def test_quota_block(self):
        with patch("providers.Codex"),patch("providers.chatgpt",side_effect=RuntimeError("Quota unavailable")),patch("providers.ollama") as local:
            with self.assertRaisesRegex(RuntimeError,"Quota"):
                orchestrate(Team("local","cloud"),"change",files,threading.Event(),lambda _:None)
            local.assert_not_called()

    def test_cancel(self):
        stop = threading.Event()
        stop.set()
        with patch("providers.ollama") as local:
            with self.assertRaises(InterruptedError):
                orchestrate(Team("local"),"change",files,stop,lambda _:None)
            local.assert_not_called()

    def test_editor_batch(self):
        w = Window(False,example=True)
        w.action.setCurrentText("Team")
        w.locals = ["fake"]
        editors = {}
        for path,source in files.items():
            w.add_file(w.root/path,source)
            editors[path] = w.editor()
        def local(name,prompt,emit,stop):
            emit("x = 2" if "COMPLETE updated" in prompt else "OK")
            return (10,2)
        with patch("providers.ollama",local),patch("providers.chatgpt") as cloud:
            for approve in [False,True]:
                with patch("team_ui.review_dialog",return_value=approve) as review:
                    w.team_run("change",Team("fake"),editors)
                    deadline = time.monotonic()+3
                    while w.busy and time.monotonic()<deadline:
                        app.processEvents()
                    self.assertFalse(w.busy)
                    review.assert_called_once()
                    for path,e in editors.items():
                        self.assertFalse(e.isReadOnly())
                        self.assertEqual(e.toPlainText(),"x = 2\n" if approve else files[path])
                        if approve:
                            e.undo()
                            self.assertEqual(e.toPlainText(),files[path])
                    cloud.assert_not_called()
        self.assertEqual(len(w.chart.values),10)
        w.close()
