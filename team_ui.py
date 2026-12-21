"""Multi-file role selection, pipeline events and in-memory approval."""
import difflib
import html
import threading
import project_tools
from dataclasses import replace
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QComboBox,QListWidget,QListWidgetItem,
    QDialogButtonBox,QPlainTextEdit,QTabWidget,QSpinBox,QHBoxLayout)
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from orchestrator import Team, orchestrate
from correction import is_test


def select_team(window):
    if not window.locals:
        window.warn("Start Ollama and refresh the model list first.")
        return
    dialog = QDialog(window)
    dialog.setWindowTitle("AutoPilot · Multi-file")
    dialog.resize(590,650)
    layout = QVBoxLayout(dialog)
    layout.setSpacing(12)
    def field(title,widget):
        layout.addWidget(QLabel(title))
        layout.addWidget(widget)
    roles = QComboBox()
    roles.addItem("Local only · plan, code and review")
    cloud = QComboBox()
    if window.allow.isChecked() and window.cloud:
        roles.addItems(["ChatGPT plans and reviews · Local codes",
                        "Local plans and reviews · ChatGPT codes"])
        cloud.addItems(window.cloud)
    field("Role assignment",roles)
    local = QComboBox()
    local.addItems(window.locals)
    for picker in [local,cloud]:
        picker.setCurrentText(window.models.currentText())
    field("Ollama",local)
    if cloud.count():
        field("ChatGPT subscription",cloud)
        cloud.setEnabled(False)
    choices = QListWidget()
    editors = {}
    for i in range(window.tabs.count()):
        e = window.tabs.widget(i)
        if e.path and e.path.suffix==".py" and e.path.is_relative_to(window.root):
            name = e.path.relative_to(window.root).as_posix()
            editors[name] = e
            item = QListWidgetItem(name,choices)
            item.setCheckState(Qt.Checked if e==window.editor() else Qt.Unchecked)
    field("Open Python files · processed in tab order, including unsaved edits",choices)
    correction = QComboBox()
    correction.addItems(["Review only","Generate, test and correct","Test and repair existing code"])
    retries = QSpinBox()
    retries.setRange(1,3)
    retries.setValue(2)
    controls = QHBoxLayout()
    controls.addWidget(correction,1)
    controls.addWidget(QLabel("Max retries"))
    controls.addWidget(retries)
    layout.addLayout(controls)
    warning = QLabel("Select source and test_*.py tabs. Tests stay fixed. Only run trusted projects. "
                     "Generated code runs automatically in temporary copies with your Windows permissions. "
                     "With ChatGPT enabled for this job, test output may be sent to Codex.")
    warning.setWordWrap(True)
    layout.addWidget(warning)
    notice = QLabel()
    notice.setWordWrap(True)
    layout.addWidget(notice)
    def explain(index):
        cloud.setEnabled(bool(index))
        automatic = correction.currentIndex()!=0
        retries.setEnabled(automatic)
        warning.setVisible(automatic)
        if index:
            count = sum(choices.item(i).checkState()==Qt.Checked and
                        not (automatic and is_test(choices.item(i).text())) for i in range(choices.count()))
            calls = count + int(index==1)
            if automatic:
                if correction.currentIndex()==2:
                    calls = int(index==1)
                calls += retries.value()*(1 if index==1 else count)
            notice.setText(f"Up to {calls} Codex requests. ChatGPT receives your prompt, selected files and generated changes. Each cloud step uses subscription quota. No paid API fallback.")
        else:
            notice.setText("Local inference only. "+("Choose a split above to overlap coding and review." if cloud.count()
                          else "Enable Include ChatGPT with available quota before opening this dialog to split roles."))
    roles.currentIndexChanged.connect(explain)
    correction.currentIndexChanged.connect(lambda _:explain(roles.currentIndex()))
    retries.valueChanged.connect(lambda _:explain(roles.currentIndex()))
    choices.itemChanged.connect(lambda _:explain(roles.currentIndex()))
    explain(0)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("Start workflow")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if not dialog.exec():
        return
    selected = {name:e for i,(name,e) in enumerate(editors.items()) if choices.item(i).checkState()==Qt.Checked}
    if not selected:
        window.warn("Open and select at least one Python file in this project.")
        return
    index = roles.currentIndex()
    limit = retries.value() if correction.currentIndex() else 0
    if limit and (not any(map(is_test,selected)) or all(map(is_test,selected))):
        window.warn("Select both source files and test_*.py files for automatic correction.")
        return
    return Team(local.currentText(),cloud.currentText() if index else "",index==2,limit,correction.currentIndex()==2),selected


def review_dialog(window, originals, proposed, reviews):
    dialog = QDialog(window)
    dialog.setWindowTitle("Review proposed changes · No files saved")
    dialog.resize(900,650)
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Review all files. Accept updates the editor buffers only. Save each file with Ctrl+S."))
    tabs = QTabWidget()
    layout.addWidget(tabs)
    for name,text in proposed.items():
        diff = "\n".join(difflib.unified_diff(originals[name].splitlines(),text.splitlines(),
                    fromfile=name,tofile=name,lineterm=""))
        if originals[name].endswith("\n") != text.endswith("\n"):
            diff += "\nFinal newline changed"
        view = QPlainTextEdit()
        view.setObjectName("code")
        view.setReadOnly(True)
        view.setPlainText("Review\n"+reviews[name]+"\n\n"+(diff or "No line changes"))
        tabs.addTab(view,name)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.button(QDialogButtonBox.Ok).setText("Accept all")
    buttons.button(QDialogButtonBox.Cancel).setText("Reject all")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return bool(dialog.exec())


class TeamWorkflow:
    def team_start(self,task):
        selected = select_team(self)
        if not selected:
            return False
        return self.team_run(task,*selected)

    def team_run(self,task,team,editors):
        if team.cloud and (not self.allow.isChecked() or team.cloud not in self.cloud):
            return self.warn("ChatGPT unavailable. Refresh connections or select Local only.")
        self.team_editors = editors
        team = replace(team,interpreter=str(self.python))
        self.originals = {k:e.toPlainText() for k,e in editors.items()}
        for e in editors.values():
            e.setReadOnly(True)
        self.target = None
        self.busy = True
        self.stop = threading.Event()
        self.cloud_job = self.stop if team.cloud else None
        self.stages = {}
        self.allow.setEnabled(False)
        self.send.setText("■")
        self.left.show()
        self.left.setCurrentIndex(0)
        self.archive_chat()
        self.has_chat=True
        self.chat.clear()
        self.chat.append("<b>You</b><br>"+html.escape(task))
        self.trace.setText("Testing existing code…" if team.check_first else "Planning changes…")
        def worker():
            try:
                result = orchestrate(team,task,self.originals,self.stop,self.bus.progress.emit)
                error = None
            except Exception as exc:
                result,error = None,str(exc) or "Stopped"
            self.bus.completed.emit((result,error,bool(team.cloud)))
        threading.Thread(target=worker,daemon=True).start()
        return True

    def team_progress(self,event):
        kind,stage,path,payload = event
        if kind=="usage":
            self.add_usage(payload)
            return
        if kind=="start":
            self.stages[stage] = f"{stage}  ·  {payload}\n{path}".strip()
        else:
            self.stages.pop(stage,None)
            mark = "× " if kind=="failed" else "✓ "
            self.chat.append("<b>"+mark+stage+"  "+html.escape(path)+"</b><br>"+html.escape(payload).replace("\n","<br>"))
        self.agent.setText("\n".join(self.stages.values()) or "Idle")
        self.trace.setText("  +  ".join(self.stages.keys()) or "Preparing review…")

    def team_finish(self,data):
        result,error,used_cloud = data
        try:
            if error or self.stop.is_set():
                self.trace.setText(error or "Stopped")
                self.chat.append("No changes applied.")
                return
            proposed,reviews = result
            if not review_dialog(self,self.originals,proposed,reviews):
                self.trace.setText("Rejected · No edits applied")
                return
            if self.stop.is_set():
                self.trace.setText("Stopped · No edits applied")
                return
            if any(e.toPlainText()!=self.originals[k] for k,e in self.team_editors.items()):
                self.trace.setText("Buffers changed. No edits applied.")
                return
            for name in proposed:
                e = self.team_editors[name]
                if proposed[name]!=self.originals[name]:
                    cur = e.textCursor()
                    cur.select(QTextCursor.Document)
                    cur.insertText(proposed[name])
            self.trace.setText("Accepted · Save each modified tab with Ctrl+S")
            project_tools.after_edit(self,[self.team_editors[name] for name in proposed])
        finally:
            self.cloud_job = None
            for e in self.team_editors.values():
                e.setReadOnly(False)
            self.team_editors = {}
            self.originals = {}
            self.busy = False
            self.allow.setEnabled(True)
            self.send.setText("➤")
            self.agent.setText("Idle")
            if used_cloud:
                self.refresh()
