"""Editor, AutoPilot context and dependency setup regression checks."""
import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox
from main import Window,create
from language import Language
from editor import PythonColors
import project_tools as tools

app=create()


class EditorQA(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.root=self.base/"project"
        self.root.mkdir()
        self.w=w=Window(False)
        self.addCleanup(self.cleanup)
        w.enter_project(self.root)
        self.path=self.root/"main.py"
        self.path.write_text("import math\n")
        w.open_file(self.path)
        self.e=w.editor()
        w.show()
        w.activateWindow()
        self.e.setFocus()
        app.processEvents()

    def cleanup(self):
        for e in self.w.all_editors():
            e.document().setModified(False)
        self.w.close()

    def test_tab_uses_selected_completion_and_undo(self):
        w,e=self.w,self.e
        w.analysis=lang=Language(w)
        lang.init_id=1
        lang.attach(e)
        e.moveCursor(e.textCursor().MoveOperation.End)
        QTest.keyClicks(e,"math.s")
        lang.pending=(99,e,e.textCursor().position(),e.document().revision())
        lang.message({"id":99,"result":[{"label":"sin"},{"label":"sqrt"}]})
        view=lang.popup.popup()
        self.assertTrue(view.isVisible())
        view.setCurrentIndex(lang.popup.completionModel().index(1,0))
        QTest.keyClick(e,Qt.Key_Tab)
        self.assertEqual(e.toPlainText(),"import math\nmath.sqrt")
        self.assertFalse(view.isVisible())
        e.undo()
        self.assertTrue(e.toPlainText().endswith("math.s"))

    def test_tab_without_popup_indents(self):
        QTest.keyClick(self.e,Qt.Key_Tab)
        self.assertTrue(self.e.toPlainText().startswith("    "))

    def test_enabling_autocorrect_schedules_existing_error(self):
        self.w.locals=["local"]
        self.e.setPlainText("print(42")
        with patch.object(QMessageBox,"question",return_value=QMessageBox.Yes):
            self.w.assist.choose(2)
        self.assertTrue(self.w.assist.timer.isActive())
        self.w.assist.choose(0)
        self.assertFalse(self.w.assist.timer.isActive())

    def test_syntax_colors_and_multiline_string(self):
        e=self.e
        e.setPlainText("def hello(s):\n    return 'hello' + str(42)  # note\ns = \"\"\"first\n# string\nlast\"\"\"")
        e.colors.rehighlight()
        def colors(i):
            return {f.format.foreground().color().name() for f in e.document().findBlockByNumber(i).layout().formats()}
        self.assertIn(PythonColors.colors["function"],colors(0))
        self.assertTrue({PythonColors.colors[k] for k in ("string","number","control","comment")}<=colors(1))
        self.assertEqual(colors(3),{PythonColors.colors["string"]})

    def test_context_buffers_and_exclusions(self):
        for f in [".env","secrets.py","auth.txt","private.md","my.key"]:
            (self.root/f).write_text("private")
        self.assertEqual(list(tools.project_files(self.root)),[Path("main.py")])
        self.e.setPlainText("new_value=123")
        data=tools.read_context(self.root,[Path("main.py")],[self.e])
        self.assertIn("new_value=123",data)
        for f in ["../other.py","auth.txt",".env"]:
            with self.assertRaises(ValueError):
                tools.read_context(self.root,[Path(f)],[])

    def test_context_other_folder_and_reset(self):
        other=self.base/"other"
        other.mkdir()
        (other/"data.py").write_text("flag=456")
        w=self.w
        w.context_root=other
        w.context_files=[Path("data.py")]
        w.locals=["local"]
        w.populate()
        with patch("providers.ollama",return_value=(0,0)) as run:
            w.ask("read","Ask")
            for _ in range(100):
                if not w.busy:
                    break
                QTest.qWait(10)
            self.assertIn("flag=456",run.call_args.args[1])
            self.assertNotIn(str(other),run.call_args.args[1])
        w.enter_project(other)
        self.assertFalse(w.context_files)
        self.assertFalse(w.history)

    def test_explicit_references(self):
        names=tools.referenced_files('Check @src/main.py and @"test files/data.py". Ignore user@example.com')
        self.assertEqual(names,[Path("src/main.py"),Path("test files/data.py")])
        with self.assertRaises(ValueError):
            tools.read_context(self.root,tools.referenced_files('read @../other.py'),[])

    def test_no_local_history_on_cloud_switch(self):
        w=self.w
        w.history_provider="Local"
        w.history=["private local response"]
        w.allow.setChecked(True)
        w.cloud=["codex"]
        w.populate()
        with patch("providers.chatgpt",return_value=(0,0)) as run:
            w.ask("review","Ask")
            for _ in range(100):
                if not w.busy:
                    break
                QTest.qWait(10)
            self.assertNotIn("private local response",run.call_args.args[1])

    def test_declining_remote_context_never_sends(self):
        w=self.w
        w.context_files=[Path("main.py")]
        w.allow.setChecked(True)
        w.cloud=["codex"]
        w.populate()
        with patch.object(QMessageBox,"question",return_value=QMessageBox.No),patch("providers.chatgpt") as cloud:
            w.ask("review","Ask")
            cloud.assert_not_called()
            self.assertFalse(w.busy)

    def test_import_mapping_local_modules_and_unknowns(self):
        (self.root/"requests.py").write_text("import yaml")
        self.path.write_text("import os, requests, internal_lib\nfrom PIL import Image\nfrom . import sibling")
        specs,unknown=tools.dependencies(self.root,[self.path])
        self.assertEqual(set(specs),{"PyYAML","Pillow"})
        self.assertEqual(unknown,["internal_lib"])

    def test_pins_and_pyproject(self):
        (self.root/"requirements.txt").write_text("requests==2.32.5 # keep\n")
        (self.root/"pyproject.toml").write_text('[project]\ndependencies=["rich>=13,<15"]')
        specs,_=tools.dependencies(self.root,[self.path],{self.path:"import requests,rich"})
        self.assertEqual(specs,["requests==2.32.5","rich>=13,<15"])

    def test_no_pip_commands_or_direct_urls_from_requirements(self):
        for entry in ("--index-url https://example.org","-e .","pkg @ https://example.org/download","pkg;echo"):
            (self.root/"requirements.txt").write_text(entry)
            with self.assertRaises(ValueError):
                tools.dependencies(self.root,[self.path])

    def test_dependency_cancel_prevents_install(self):
        self.path.write_text("import requests")
        with patch.object(QMessageBox,"exec",return_value=0),patch.object(tools,"install_step") as install:
            self.assertFalse(tools.prepare(self.w,[self.path]))
            install.assert_not_called()

    def test_ai_preview_scanned_in_memory_after_acceptance(self):
        self.e.setPlainText("import numpy")
        with patch.object(tools,"prepare") as prepare:
            tools.after_edit(self.w,[self.e])
            self.assertEqual(prepare.call_args.kwargs["buffers"][self.path],"import numpy")
        self.assertEqual(self.path.read_text(),"import math\n")
