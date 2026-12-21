import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import unittest
from unittest.mock import patch
import time
import json
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from PySide6.QtCore import Qt
from main import create,Window
from assistance import safe_fix,parse_line

app = create()


class AssistanceTests(unittest.TestCase):
    def setUp(self):
        self.w = Window(False,example=True)
        self.w.show()
        self.w.new()
        self.e = self.w.editor()
        self.w.refresh = lambda:None
        self.w.allow.setChecked(True)
        self.w.cloud = ["fake"]
        self.w.populate()
        self.e.setFocus()
        app.processEvents()

    def tearDown(self):
        self.e.document().setModified(False)
        self.w.close()

    def respond(self,line,fix=False,auto=False,interrupt=None):
        def fake(name,prompt,emit,stop):
            emit(json.dumps({"line":line}))
            return (20,5)
        with patch("providers.chatgpt",fake):
            if auto:
                with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
                    self.w.assist.choose(2)
                self.w.assist.idle()
            else:
                QTest.keyClick(self.e,Qt.Key_Period if fix else Qt.Key_Space,Qt.ControlModifier)
            if interrupt:
                interrupt()
            end = time.monotonic()+3
            while self.w.assist.current and time.monotonic()<end:
                app.processEvents()
            self.assertIsNone(self.w.assist.current)
            self.assertTrue(self.w.chart.values)

    def test_completion(self):
        QTest.keyClicks(self.e,"value = ")
        self.respond("value = 42")
        self.assertEqual(self.e.ghost,"42")
        self.assertEqual(self.e.toPlainText(),"value = ")
        QTest.keyClick(self.e,Qt.Key_Tab)
        self.assertEqual(self.e.toPlainText(),"value = 42")
        self.e.undo()
        self.assertEqual(self.e.toPlainText(),"value = ")

    def test_dismiss(self):
        QTest.keyClicks(self.e,"prnit(2)")
        self.respond("print(2)",fix=True)
        self.assertTrue(self.e.has_hint)
        QTest.keyClick(self.e,Qt.Key_Escape)
        self.assertFalse(self.e.has_hint)
        self.assertEqual(self.e.toPlainText(),"prnit(2)")

    def test_stale(self):
        self.e.insertPlainText("value = ")
        self.respond("value = 42",interrupt=lambda:self.e.insertPlainText("3"))
        self.assertFalse(self.e.has_hint)
        self.assertEqual(self.e.toPlainText(),"value = 3")

    def test_autocorrect(self):
        self.e.insertPlainText("print(1")
        self.respond("print(1)",auto=True)
        self.assertEqual(self.e.toPlainText(),"print(1)")
        self.e.undo()
        self.assertEqual(self.e.toPlainText(),"print(1")
        self.w.new()
        self.assertEqual(self.w.assist_mode.currentIndex(),0)

    def test_invalid_fixes(self):
        self.assertFalse(safe_fix("print(2",0,"print(1)"))
        self.assertFalse(safe_fix("print(2",0,"print(2]"))
        self.assertFalse(safe_fix("x = 2",0,"x = 2,"))
        self.assertIsNone(parse_line('{"line":"other"}',"x",False))
        self.assertIsNone(parse_line('{"line":"one\\ntwo"}',"x",True))

    def test_disabled(self):
        self.w.allow.setChecked(False)
        with patch("providers.chatgpt") as provider:
            self.w.assist.request()
            provider.assert_not_called()

    def test_revoking_cloud_drops_pending_completion(self):
        self.e.insertPlainText("value = ")
        self.w.assist_mode.setCurrentIndex(1)
        self.respond("value = 42",interrupt=lambda:self.w.allow.setChecked(False))
        self.assertFalse(self.e.has_hint)
        self.assertEqual(self.e.toPlainText(),"value = ")
        self.assertEqual(self.w.assist_mode.currentIndex(),0)
