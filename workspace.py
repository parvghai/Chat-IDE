"""Project state, search, Python environments and graphical debug controls."""
import json
import project_tools
import os
from pathlib import Path
import re
import sys
import uuid
from PySide6.QtCore import Qt, QProcess, QStandardPaths, QTimer, QSaveFile, QIODevice
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (QDialog,QWidget,QLabel,QLineEdit,QPushButton,QVBoxLayout,QHBoxLayout,
    QListWidget,QListWidgetItem,QMessageBox,QFileDialog,QInputDialog,QPlainTextEdit,QTreeWidget,
    QTreeWidgetItem,QTextBrowser,QCheckBox,QComboBox)

BASE = Path(__file__).resolve().parent
DEFAULT_PYTHON = Path(sys.executable).with_name("python.exe") if os.name=="nt" else Path(sys.executable)


def btn(title,action):
    b=QPushButton(title)
    b.clicked.connect(lambda:action())
    b.setCursor(Qt.PointingHandCursor)
    return b


def column(title):
    w=QWidget()
    layout=QVBoxLayout(w)
    layout.setContentsMargins(12,12,12,12)
    header=QLabel(title)
    header.setObjectName("title")
    layout.addWidget(header)
    return w


def across(*widgets):
    layout=QHBoxLayout()
    for w in widgets:
        layout.addWidget(w)
    return layout


def project_matches(root,query,buffers,case=False):
    needle = query if case else query.casefold()
    for folder,dirs,files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in
            {"__pycache__","node_modules","venv","dist","build","runtime","tools"}
            and not (Path(folder)/d/"pyvenv.cfg").exists() and not (Path(folder)/d).is_symlink()]
        for name in sorted(files):
            path=Path(folder)/name
            if name.startswith(".") or path.is_symlink() or path.suffix.lower() in {".exe",".dll",".pyd",".pyc",".png",".jpg",".zip"}:
                continue
            try:
                if not path.resolve().is_relative_to(root) or path.stat().st_size>2_000_000:
                    continue
                source=buffers[path] if path in buffers else path.read_text(encoding="utf-8")
            except (OSError,UnicodeError):
                continue
            if "\0" in source:
                continue
            for n,line in enumerate(source.splitlines(),1):
                if needle in (line if case else line.casefold()):
                    yield path,n,line.strip()[:160]
            yield None


class EnvironmentDialog(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.w=w
        self.setWindowTitle("Python environments and packages")
        self.resize(690,550)
        layout=QVBoxLayout(self)
        self.paths=QComboBox()
        self.paths.setMinimumWidth(300)
        self.paths.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        layout.addWidget(QLabel("Project interpreter · Run, Debug, tests, terminal and Pyright"))
        layout.addWidget(self.paths)
        self.browse=btn("Choose interpreter…",self.choose)
        self.make=btn("Create venv…",self.create_env)
        self.use=btn("Use selected",self.activate)
        layout.addLayout(across(self.browse,self.make,self.use))
        layout.addWidget(QLabel("Installed packages · active interpreter"))
        self.packages=QListWidget()
        self.packages.itemClicked.connect(lambda item:self.entry.setText(item.data(Qt.UserRole)))
        layout.addWidget(self.packages)
        self.entry=QLineEdit()
        self.entry.setPlaceholderText("Package name or name==version")
        self.install=btn("Install / upgrade",lambda:self.change(False))
        self.remove=btn("Uninstall",lambda:self.change(True))
        layout.addLayout(across(self.entry,self.install,self.remove))
        self.wheel=btn("Install a local wheel…",self.local_wheel)
        layout.addWidget(self.wheel)
        self.console=QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMaximumHeight(110)
        layout.addWidget(self.console)
        self.proc=QProcess(self)
        self.proc.setWorkingDirectory(str(BASE))
        self.proc.finished.connect(self.on_process_exit)
        self.proc.errorOccurred.connect(lambda _:self.fail(self.proc.errorString()))
        self.sync()
        self.refresh()

    def sync(self):
        self.paths.clear()
        for p in dict.fromkeys([self.w.python,DEFAULT_PYTHON,*self.w.environments]):
            if Path(p).is_file():
                self.paths.addItem(str(p))
        self.paths.setToolTip(str(self.w.python))

    def fail(self,text):
        self.console.appendPlainText(text)
        self.lock(False)

    def lock(self,busy):
        for item in (self.make,self.browse,self.use,self.install,self.remove,self.paths,self.wheel):
            item.setEnabled(not busy)

    def launch(self,args,action):
        self.action=action
        self.lock(True)
        self.console.setPlainText("Working…")
        self.proc.start(str(self.w.python),["-I","-B",*args])

    def refresh(self):
        self.launch(["-m","pip","list","--format=json","--disable-pip-version-check"],"list")

    def on_process_exit(self,code,*_):
        out=bytes(self.proc.readAllStandardOutput()).decode("utf8","replace")
        err=bytes(self.proc.readAllStandardError()).decode("utf8","replace")
        self.lock(False)
        if code:
            self.console.setPlainText((err+out)[-3000:])
            return
        if self.action=="list":
            self.packages.clear()
            try:
                data=json.loads(out)
            except ValueError:
                return self.fail("Could not read the pip package list.")
            for pkg in data:
                item=QListWidgetItem(f"{pkg['name']}    {pkg['version']}",self.packages)
                item.setData(Qt.UserRole,pkg["name"])
            self.console.setPlainText(str(self.w.python)+"\n"+getattr(self,"last_message",""))
        elif self.action=="create":
            self.activate(self.created)
        else:
            self.last_message=out.strip()[-600:]
            self.w.restart_analysis()
            self.refresh()

    def choose(self):
        file=QFileDialog.getOpenFileName(self,"Select trusted Python",str(self.w.root),"Python (python.exe python3.exe python python3)")[0]
        if file:
            self.activate(Path(file))

    def activate(self,path=None):
        path=path or Path(self.paths.currentText())
        if not path.is_file():
            return self.fail("Interpreter not found.")
        self.w.choose_python(path)
        self.sync()
        self.last_message="Interpreter selected"
        self.refresh()

    def create_env(self):
        name,ok=QInputDialog.getText(self,"Create environment","New folder name inside this project",text=".venv")
        if not ok:
            return
        if not re.fullmatch(r"[a-zA-Z0-9._-]+",name) or name in (".","..") or (self.w.root/name).exists():
            return self.fail("Choose a new folder name that does not already exist.")
        path=self.w.root/name
        self.created=path/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        self.launch(["-m","venv",str(path)],"create")

    def local_wheel(self):
        file=QFileDialog.getOpenFileName(self,"Select trusted wheel",str(self.w.root),"Python wheel (*.whl)")[0]
        if not file:
            return
        if self.w.python==DEFAULT_PYTHON:
            return self.fail("Choose a project environment for local wheels.")
        if QMessageBox.question(self,"Install wheel",f"Install {file} into {self.w.python}?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.launch(["-m","pip","--no-input","install","--no-index",file],"package")

    def change(self,remove):
        name=self.entry.text().strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*(==[A-Za-z0-9.+_-]+)?",name):
            return self.fail("Enter a package name or an exact version.")
        if self.w.python==DEFAULT_PYTHON and name.lower().split("==")[0].replace("_","-") in (
                "pyside6","pyside6-essentials","shiboken6","pip"):
            return self.fail("Use a project environment for this package.")
        verb="Uninstall" if remove else "Install or upgrade"
        if QMessageBox.question(self,verb,f"{verb} {name} in {self.w.python}?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        self.launch(["-m","pip","--disable-pip-version-check","--no-input",*(["uninstall","-y"] if remove else ["install","--upgrade"]),name],"package")

    def reject(self):
        if self.proc.state()!=QProcess.NotRunning:
            self.console.setPlainText("Wait for the environment operation to finish.")
            return
        super().reject()


class Workspace:
    def init_workspace(self,enabled):
        self.python=DEFAULT_PYTHON
        self.environments=[]
        self.debugging=False
        self.paused_editor=None
        self.analysis=None
        self.session_file=None
        self.sessions={}
        self.last_root=""
        self.recent=[]
        self.pins=[]
        self.resume_last=False
        self.in_project=False
        self.transcripts=[]
        self.session_enabled=enabled and not os.getenv("CHAT_IDE_TEMP_SESSION")
        if self.session_enabled:
            self.session_file=Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))/"Chat-IDE"/"workspace-v1.json"
            try:
                data=json.loads(self.session_file.read_text(encoding="utf-8"))
                projects=data["projects"]
                if not isinstance(projects,dict):
                    return
                self.sessions={k:v for k,v in projects.items() if isinstance(v,dict)}
                self.last_root=str(data.get("root",""))
                ordered=data.get("recent",[self.last_root,*reversed(self.sessions)])
                self.recent=list(dict.fromkeys(k for k in ordered if isinstance(k,str)
                    and k in self.sessions and Path(k).is_absolute() and Path(k)!=BASE/"inventory-app"))
                self.pins=[k for k in data.get("pins",[]) if k in self.recent]
                self.resume_last=data.get("resume_last") is True
            except (OSError,ValueError,TypeError,KeyError):
                pass

    def snapshot(self):
        if not self.session_file or not self.in_project or self.standalone:
            return
        tabs=[]
        active=0
        for i in range(self.tabs.count()):
            e=self.tabs.widget(i)
            if e.path and e.path.is_file():
                if i<=self.tabs.currentIndex():
                    active=len(tabs)
                tabs.append([str(e.path),e.textCursor().position(),sorted(e.breaks)])
        state=self.sessions.setdefault(str(self.root),{})
        state.update(tabs=tabs,active=active,sizes=self.parts.sizes(),
            python=str(self.python),environments=list(map(str,self.environments)),chats=self.transcripts,
            current=self.chat.toPlainText()[-60000:] if self.has_chat else "")
        self.write_session()

    def write_session(self):
        if not self.session_file:
            return
        try:
            self.session_file.parent.mkdir(exist_ok=True,parents=True)
            data=json.dumps(dict(projects=self.sessions,root=self.last_root,
                recent=self.recent,pins=self.pins,resume_last=self.resume_last),ensure_ascii=False).encode()
            f=QSaveFile(str(self.session_file))
            if not f.open(QIODevice.WriteOnly) or f.write(data)!=len(data) or not f.commit():
                raise OSError(f.errorString())
        except OSError as exc:
            self.statusBar().showMessage(f"Session save failed: {exc}",6000)

    def restore(self):
        state=self.sessions.get(str(self.root),{})
        self.environments=[Path(p) for p in state.get("environments",[]) if Path(p).is_file()]
        saved=Path(state.get("python",""))
        self.choose_python(saved if saved in self.environments else DEFAULT_PYTHON,restart=False)
        self.transcripts=state.get("chats",[])
        self.has_chat=False
        self.welcome()
        if state.get("current"):
            self.chat.setPlainText(state["current"])
            self.has_chat=True
        for filename,position,breaks in state.get("tabs",[]):
            path=Path(filename)
            if path.is_file():
                self.open_file(path)
                e=self.editor()
                if e and e.path==path:
                    c=e.textCursor()
                    c.setPosition(min(position,e.document().characterCount()-1))
                    e.setTextCursor(c)
                    e.breaks=set(breaks)
        if not state and self.root==BASE/"inventory-app":
            for name in ("inventory.py","report.py","test_report.py"):
                if (self.root/name).is_file():
                    self.open_file(self.root/name)
            self.tabs.setCurrentIndex(1)
        if self.tabs.count():
            self.tabs.setCurrentIndex(max(0,min(self.tabs.count()-1,state.get("active",self.tabs.currentIndex()))))
        if state.get("sizes"):
            self.parts.setSizes(state["sizes"])

    def archive_chat(self):
        if self.has_chat:
            self.transcripts.insert(0,self.chat.toPlainText()[-60000:])
            del self.transcripts[25:]
        self.has_chat=False

    def history_dialog(self):
        if self.busy or self.pending:
            return self.warn("Finish the current task first.")
        d=QDialog(self)
        d.setWindowTitle("Local chat history")
        d.resize(660,500)
        layout=QVBoxLayout(d)
        layout.addWidget(QLabel("Saved on this device for this project. Restored chats are for reading only."))
        entries=QComboBox()
        text=QPlainTextEdit()
        text.setReadOnly(True)
        all_text=([self.chat.toPlainText()] if self.has_chat else [])+self.transcripts
        entries.currentIndexChanged.connect(lambda i:text.setPlainText(all_text[i]) if i>=0 else None)
        for i,t in enumerate(all_text):
            entries.addItem(str(i+1)+"   "+" ".join(t.split())[:72])
        layout.addWidget(entries)
        layout.addWidget(text)
        def clear():
            if QMessageBox.question(d,"Clear chat history","Delete all saved chats for this project?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
                self.has_chat=False
                self.transcripts=[]
                self.welcome()
                self.snapshot()
                d.accept()
        layout.addWidget(btn("Clear project chats",clear))
        d.exec()

    def choose_python(self,path,restart=True):
        self.python=path
        if path!=DEFAULT_PYTHON and path not in self.environments:
            self.environments.append(path)
        self.python_label.setText("Python "+(sys.version.split()[0] if path==DEFAULT_PYTHON else path.parent.parent.name))
        self.python_label.setToolTip(str(path))
        if restart:
            self.restart_analysis()
            self.snapshot()

    def environments_dialog(self):
        if self.busy or self.proc.state()!=QProcess.NotRunning:
            return self.warn("Stop the running task before changing environments.")
        d=EnvironmentDialog(self)
        d.exec()
        d.deleteLater()

    def restart_analysis(self):
        if self.analysis:
            for e in self.analysis.editors():
                e.diagnose([])
            self.analysis.start()

    def search_panel(self):
        panel=column("Project search")
        self.query=QLineEdit()
        self.query.setPlaceholderText("Find across files…")
        self.match_case=QCheckBox("Match case")
        self.results=QListWidget()
        self.search_status=QLabel("Search text files and open buffers")
        self.scanner=QTimer(self,interval=10)
        self.scanner.timeout.connect(self.scan_batch)
        self.query.returnPressed.connect(self.search)
        self.query.textEdited.connect(lambda *_:self.scanner.stop())
        self.results.itemActivated.connect(self.jump_result)
        panel.layout().addLayout(across(self.query,btn("Find",self.search)))
        panel.layout().addWidget(self.match_case)
        panel.layout().addWidget(self.search_status)
        panel.layout().addWidget(self.results)
        return panel

    def reveal(self,n):
        self.left.show()
        self.left.setCurrentIndex(n)
        if n==2:
            self.query.setFocus()
            self.query.selectAll()

    def search(self):
        self.scanner.stop()
        self.results.clear()
        if not self.query.text():
            return
        buffers={e.path:e.toPlainText() for e in self.all_editors() if e.path}
        self.matches=project_matches(self.root,self.query.text(),buffers,self.match_case.isChecked())
        self.search_status.setText("Searching…")
        self.scanner.start()

    def scan_batch(self):
        for _ in range(60):
            try:
                match=next(self.matches)
            except StopIteration:
                self.scanner.stop()
                self.search_status.setText(f"{self.results.count()} matches")
                return
            if match:
                path,n,line=match
                self.add_result(path,n,line)
                if self.results.count()>=1000:
                    self.scanner.stop()
                    self.search_status.setText("Showing the first 1,000 matches")
                    return

    def add_result(self,path,n,text):
        item=QListWidgetItem(f"{path.name}  ·  {n}\n{text}",self.results)
        item.setToolTip(f"{path}\n{text}")
        item.setData(Qt.UserRole,(str(path),n))

    def jump_result(self,item):
        path,n=item.data(Qt.UserRole)
        if not path:
            if item.editor in self.all_editors():
                self.tabs.setCurrentWidget(item.editor)
                item.editor.setTextCursor(QTextCursor(item.editor.document().findBlockByNumber(n-1)))
            return
        self.jump(Path(path),n)

    def jump(self,path,n):
        if self.pending:
            return
        self.open_file(path)
        e=self.editor()
        if e and e.path==path:
            c=e.textCursor()
            b=e.document().findBlockByNumber(n-1)
            if b.isValid():
                c.setPosition(b.position())
                e.setTextCursor(c)
                e.centerCursor()
                e.setFocus()
            return e

    def problems(self):
        self.reveal(2)
        self.scanner.stop()
        self.results.clear()
        for e in self.all_editors():
            for issue in e.issues:
                n=issue["range"]["start"]["line"]+1
                if e.path:
                    self.add_result(e.path,n,issue["message"])
                else:
                    item=QListWidgetItem(f"Untitled · {n}\n"+issue["message"],self.results)
                    item.setData(Qt.UserRole,("",n))
                    item.editor=e
        self.search_status.setText(f"{self.results.count()} issues in open tabs")

    def all_editors(self):
        return [self.tabs.widget(i) for i in range(self.tabs.count())]

    def debug_panel(self):
        panel=column("Debugger")
        layout=panel.layout()
        self.debug_status=QLabel("F9 sets a breakpoint")
        self.debug_status.setWordWrap(True)
        layout.addWidget(self.debug_status)
        layout.addLayout(across(btn("Debug",self.debug),btn("Continue",lambda:self.resume("continue")),btn("Stop",self.proc.kill)))
        layout.addLayout(across(*[btn(title,lambda a=a:self.resume(a)) for title,a in
                                   [("Over","over"),("Into","into"),("Out","out")]]))
        self.variables=QTreeWidget()
        self.variables.setHeaderLabels(["Variable","Value"])
        layout.addWidget(self.variables,2)
        layout.addWidget(QLabel("Call stack"))
        self.stack=QListWidget()
        layout.addWidget(self.stack,1)
        return panel

    def toggle_break(self):
        e=self.editor()
        if e and not e.isReadOnly():
            e.toggle_break(e.textCursor().blockNumber()+1)

    def breakpoints(self):
        return {str(e.path):sorted(e.breaks) for e in self.all_editors() if e.path and e.breaks}

    def debug(self):
        if self.debugging:
            return self.resume("continue")
        e=self.editor()
        if self.proc.state()!=QProcess.NotRunning or not e or self.pending or self.busy:
            return self.statusBar().showMessage("Open a Python file and stop other tasks first.",5000)
        if (not e.path or e.document().isModified()) and not self.save(e):
            return
        if not project_tools.prepare(self,[e.path]):
            return
        self.reveal(3)
        self.debugging=True
        self.debug_buffer=""
        self.marker="CHATDEBUG"+uuid.uuid4().hex
        self.debug_status.setText("Running…")
        self.variables.clear()
        self.stack.clear()
        self.start(str(self.python),["-u",str(BASE/"debug_runner.py"),str(e.path),
                                     json.dumps(dict(marker=self.marker,breaks=self.breakpoints()))])

    def debug_read(self,text):
        self.debug_buffer+=text
        while "\n" in self.debug_buffer:
            part,self.debug_buffer=self.debug_buffer.split("\n",1)
            if not part.startswith(self.marker):
                if part.strip():
                    self.log(part.rstrip())
                continue
            data=json.loads(part[len(self.marker):])
            path=Path(data["path"])
            n=data["line"]
            e=self.jump(path,n) if path.is_file() else None
            if e:
                e.paused=n
                e.gutter.update()
            self.paused_editor=e
            self.debug_status.setText(f"Paused · {path.name} · line {n}")
            self.variables.clear()
            for k,v in data["values"].items():
                item=QTreeWidgetItem(self.variables,[k,v])
                item.setToolTip(1,v)
            self.stack.clear()
            self.stack.addItems(data["stack"])
            self.cmd.setEnabled(False)
            self.reveal(3)

    def unpause(self):
        if self.paused_editor:
            self.paused_editor.paused=None
            self.paused_editor.gutter.update()
        self.paused_editor=None
        self.cmd.setEnabled(True)

    def resume(self,action):
        if self.debugging and not self.cmd.isEnabled():
            self.unpause()
            self.proc.write((json.dumps(dict(action=action,breaks=self.breakpoints()))+"\n").encode())
            self.debug_status.setText("Running…")
