import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
os.environ["CHAT_IDE_TEMP_SESSION"]="1"
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import sys
import subprocess
import zipfile
from main import Window,create
from workspace import EnvironmentDialog,DEFAULT_PYTHON,project_matches
from language import Language
from PySide6.QtCore import QProcess,Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest

app=create()


def wait(predicate,seconds=15):
    until=time.monotonic()+seconds
    while not predicate():
        app.processEvents()
        time.sleep(.015)
        if time.monotonic()>until:
            raise AssertionError("Timed out waiting for "+str(predicate))
    app.processEvents()


class Workflows(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name).resolve()
        self.w=w=Window(False,example=True)
        w.warn=lambda msg:self.fail(str(msg))
        w.close_all()
        w.load_project(self.root)
        self.path=self.root/"script.py"
        self.path.write_text("first = 40\nanswer = first + 2\nprint(answer)\n")
        w.show()
        w.open_file(self.path)
        self.e=w.editor()
        app.processEvents()

    def tearDown(self):
        w=self.w
        if w.proc.state()!=QProcess.NotRunning:
            w.proc.kill()
            w.proc.waitForFinished()
        for e in w.all_editors():
            e.document().setModified(False)
        w.close()
        self.temp.cleanup()

    def test_debugger(self):
        w=self.w
        self.e.toggle_break(2)
        w.debug()
        wait(lambda:w.paused_editor or not w.debugging)
        self.assertEqual(self.e.paused,2,w.out.toPlainText())
        self.assertEqual(w.variables.topLevelItem(0).text(1),"40")
        w.resume("over")
        wait(lambda:w.paused_editor or not w.debugging)
        self.assertEqual(self.e.paused,3)
        w.resume("continue")
        wait(lambda:not w.debugging)
        self.assertIn("42",w.out.toPlainText())

    def test_search(self):
        w=self.w
        self.e.setPlainText("changed in the editor")
        (self.root/"sub").mkdir()
        (self.root/"sub"/"text.md").write_text("changed on disk")
        w.query.setText("CHANGED")
        w.search()
        wait(lambda:not w.scanner.isActive())
        self.assertEqual(w.results.count(),2)
        w.jump_result(w.results.item(1))
        self.assertEqual(w.editor().path.name,"text.md")

    def test_history(self):
        w=self.w
        w.session_file=self.root/"session.json"
        w.chat.setPlainText("My first chat")
        w.has_chat=True
        w.welcome()
        w.has_chat=True
        w.chat.setPlainText("Second chat")
        self.e.toggle_break(2)
        self.e.moveCursor(QTextCursor.End)
        w.snapshot()
        w.close_all()
        w.restore()
        self.assertEqual(w.editor().path,self.path)
        self.assertEqual(w.editor().breaks,{2})
        self.assertTrue(w.editor().textCursor().atEnd())
        self.assertIn("Second chat",w.chat.toPlainText())
        self.assertEqual(w.transcripts,["My first chat"])
        self.assertFalse(w.allow.isChecked())

    def test_environment(self):
        w=self.w
        d=EnvironmentDialog(w)
        wait(lambda:d.make.isEnabled())
        self.assertGreater(d.packages.count(),0,d.console.toPlainText())
        with patch("workspace.QInputDialog.getText",return_value=(".venv",True)):
            d.create_env()
        wait(lambda:d.make.isEnabled(),60)
        self.assertEqual(w.python,self.root/".venv/Scripts/python.exe",d.console.toPlainText())
        self.assertTrue(w.python.is_file())
        wheel=self.root/"chatide_probe-1.0-py3-none-any.whl"
        with zipfile.ZipFile(wheel,"w") as archive:
            meta="chatide_probe-1.0.dist-info/"
            archive.writestr("chatide_probe.py","VALUE = 42\n")
            archive.writestr(meta+"WHEEL","Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
            archive.writestr(meta+"METADATA","Metadata-Version: 2.1\nName: chatide-probe\nVersion: 1.0\n")
            archive.writestr(meta+"RECORD","chatide_probe.py,,\n"+meta+"WHEEL,,\n"+meta+"METADATA,,\n"+meta+"RECORD,,\n")
        from PySide6.QtWidgets import QMessageBox
        with patch("workspace.QFileDialog.getOpenFileName",return_value=(str(wheel),"")),patch("workspace.QMessageBox.question",return_value=QMessageBox.Yes):
            d.local_wheel()
            wait(lambda:d.make.isEnabled())
            self.assertTrue(any("chatide" in d.packages.item(i).text() for i in range(d.packages.count())),d.console.toPlainText())
            d.entry.setText("chatide-probe")
            d.change(True)
            wait(lambda:d.make.isEnabled())
            self.assertFalse(any("chatide" in d.packages.item(i).text() for i in range(d.packages.count())))
        self.path.write_text("import sys\nprint(sys.executable)")
        w.run()
        wait(lambda:w.proc.state()==QProcess.NotRunning)
        self.assertIn(str(w.python),w.out.toPlainText())
        d.activate(DEFAULT_PYTHON)
        wait(lambda:d.make.isEnabled())
        d.close()

    def test_pyright(self):
        w=self.w
        e=self.e
        w.analysis=Language(w)
        w.analysis.attach(e)
        e.setPlainText("import math\nx: int = 'wrong'\nmath.sq")
        e.moveCursor(QTextCursor.End)
        w.analysis.start()
        wait(lambda:w.analysis.ready)
        wait(lambda:any(i["range"]["start"]["line"]==1 for i in e.issues))
        self.assertTrue(e.marks)
        w.analysis.complete()
        wait(lambda:"sqrt" in w.analysis.model.stringList())
        w.analysis.insert("sqrt")
        self.assertTrue(e.toPlainText().endswith("math.sqrt"))
        e.setPlainText("x: int = 3")
        wait(lambda:w.analysis.state[e][2]=="x: int = 3")
        self.assertEqual(e.issues,[])
