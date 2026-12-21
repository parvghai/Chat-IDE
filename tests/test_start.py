import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox, QLineEdit, QPushButton
from main import Window, create

app=create()


class StartTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.w=Window(False)
        self.w.session_file=self.root/"Chat-IDE"/"workspace-v1.json"
        self.w.show()
        self.addCleanup(self.w.close)
        app.processEvents()

    def reopen(self):
        with patch.dict(os.environ,{"CHAT_IDE_TEMP_SESSION":""}), \
             patch("workspace.QStandardPaths.writableLocation",return_value=str(self.root)), \
             patch.object(Window,"refresh"),patch.object(Window,"restart_analysis"):
            w=Window()
        self.addCleanup(w.close)
        return w

    def test_launch_and_resume(self):
        w=self.w
        self.assertEqual(w.pages.currentWidget(),w.home)
        self.assertFalse(w.tabs.count())
        self.assertFalse(w.allow.isChecked())
        script=self.root/"example.py"
        script.write_text("x=2")
        w.enter_project(self.root)
        w.open_file(script)
        w.show_home()
        w.home.pin(str(self.root))
        other=self.reopen()
        self.assertFalse(other.in_project)
        self.assertEqual(other.pins,[str(self.root)])
        other.close()
        w.home.resume.click()
        restored=self.reopen()
        self.assertEqual(restored.editor().path,script)
        restored.close()
        w.home.remove(str(self.root))
        self.assertFalse(self.reopen().in_project)
        self.assertTrue(script.exists())

    def test_missing_last_folder(self):
        file=self.w.session_file
        file.parent.mkdir()
        file.write_text(json.dumps(dict(root=str(self.root/"missing"),projects={},resume_last=True)))
        self.assertFalse(self.reopen().in_project)

    def test_open_single_file_preserves_project(self):
        w=self.w
        a=self.root/"a.py"
        b=self.root/"b.py"
        a.touch()
        b.touch()
        w.enter_project(self.root)
        w.open_file(a)
        w.show_home()
        w.open_file(b)
        self.assertEqual(w.tabs.count(),1)
        self.assertEqual(w.editor().path,b)
        w.show_home()
        w.home.list.findChild(QPushButton,"recent").click()
        self.assertEqual(w.editor().path,a)

    def test_create(self):
        def fill():
            dialog=app.activeModalWidget()
            name,location=dialog.findChildren(QLineEdit)
            name.setText("hello")
            location.setText(str(self.root))
            dialog.accept()
        QTimer.singleShot(20,fill)
        self.w.home.create_project()
        self.assertEqual(self.w.editor().path,self.root/"hello"/"main.py")
        self.assertTrue(self.w.editor().path.exists())

    def test_local_switch_and_consent(self):
        w=self.w
        w.enter_project(self.root)
        w.new()
        w.locals=["local"]
        w.populate()
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            QTest.keyClick(w.assist_mode,Qt.Key_End)
        self.assertEqual(w.assist_mode.currentIndex(),2)
        self.assertEqual(w.editor().assistance,(2,"Local","local"))
        w.new()
        self.assertEqual(w.assist_mode.currentIndex(),0)
        w.tabs.setCurrentIndex(0)
        self.assertEqual(w.assist_mode.currentIndex(),2)
        w.connections(([],[],{},"Off","Offline"))
        self.assertEqual(w.assist_status.text(),"Paused")
        with patch("providers.chatgpt") as cloud,patch("providers.ollama") as local:
            w.editor().insertPlainText("print(1")
            w.assist.request(True,True)
            local.assert_not_called()
            cloud.assert_not_called()
        w.editor().document().setModified(False)

    def test_loading_and_disconnect(self):
        w=self.w
        w.enter_project(self.root)
        w.new()
        w.allow.setChecked(True)
        w.checking=True
        w.assist.choose(2)
        self.assertIsNotNone(w.assist.waiting)
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            w.connections(([],["model"],{},"Connected",""))
        self.assertEqual(w.assist_mode.currentIndex(),2)
        w.allow.setChecked(False)
        self.assertEqual(w.assist_mode.currentIndex(),0)

    def test_declined_consent(self):
        w=self.w
        w.enter_project(self.root)
        w.new()
        w.locals=["local"]
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No):
            QTest.keyClick(w.assist_mode,Qt.Key_End)
        self.assertEqual(w.assist_mode.currentIndex(),0)
        self.assertFalse(w.assist.timer.isActive())
