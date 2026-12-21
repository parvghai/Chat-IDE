"""Project launcher. No project files or analysis processes open on the welcome screen."""
from pathlib import Path
import shutil
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, QProcess, QProcessEnvironment
from PySide6.QtGui import QPainter, QPen, QColor, QPixmap
from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QMenuBar, QCheckBox, QScrollArea, QFrame, QDialog, QFileDialog, QLineEdit,
    QDialogButtonBox, QPlainTextEdit, QComboBox, QInputDialog, QMessageBox)


def symbol(kind):
    pm=QPixmap(48,48)
    pm.fill(Qt.transparent)
    painter=QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(2,2)
    painter.setPen(QPen(QColor("#eee"),1.5,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    def stroke(*points):
        for a,b in zip(points,points[1:]):
            painter.drawLine(*a,*b)
    if kind=="folder":
        stroke((2,6),(2,19),(21,19),(21,7),(11,7),(9,4),(2,4),(2,6))
    elif kind=="clone":
        stroke((6,7),(6,17))
        stroke((18,9),(18,11),(16,13),(10,13),(6,16))
        for x,y in [(6,4),(6,20),(18,6)]:
            painter.drawEllipse(x-2,y-2,4,4)
    else:
        stroke((5,2),(14,2),(19,7),(19,22),(5,22),(5,2))
        if kind=="file":
            stroke((14,2),(14,7),(19,7))
            for y in [12,16]:
                stroke((9,y),(15,y))
        else:
            stroke((12,9),(12,15))
            stroke((9,12),(15,12))
    painter.end()
    pm.setDevicePixelRatio(2)
    return pm


def action(title, callback, style="plain"):
    b=QPushButton(title)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda:callback())
    return b


def text(value,size=14,bold=False):
    label=QLabel(value)
    label.setTextFormat(Qt.PlainText)
    label.setStyleSheet(f"font: {600 if bold else 400} {size}pt 'Segoe UI';")
    return label


def rule(vertical=False):
    line=QFrame()
    line.setStyleSheet("background:#444")
    if vertical:
        line.setFixedWidth(1)
    else:
        line.setFixedHeight(1)
    return line


class StartPage(QWidget):
    def __init__(self,w,base):
        super().__init__()
        self.w=w
        self.base=base
        self.clone_job=None
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(0)
        bar=QHBoxLayout()
        bar.setContentsMargins(14,6,12,6)
        icon=QLabel()
        icon.setPixmap(w.windowIcon().pixmap(30,30))
        bar.addWidget(icon)
        bar.addWidget(text("Chat-IDE    ",13,True))
        menus=QMenuBar()
        bar.addWidget(menus)
        bar.addStretch()
        for title,items in [
            ("File",[("New Project",self.create_project,"Ctrl+N"),("Open Folder",w.folder,"Ctrl+Shift+O"),
                     ("Open File",w.open_file,"Ctrl+O"),("Clone Repository",self.clone,""),
                     ("Open Example Project",lambda:w.enter_project(base/"inventory-app"),""),
                     ("Exit",w.close,"Alt+F4")]),
            ("Edit",[("Clear Recent Projects",self.clear_recent,"")]),
            ("View",[("Refresh Connections",w.refresh,"F5")]),
            ("Tools",[("Settings",w.settings,""),("Create with AI",lambda:self.create_project(True),"")]),
            ("Help",[("About Chat-IDE",lambda:QMessageBox.about(w,"Chat-IDE",w.windowTitle()),"")])]:
            menu=menus.addMenu(title)
            for name,callback,key in items:
                item=menu.addAction(name)
                item.triggered.connect(lambda checked=False,fn=callback:fn())
                item.setShortcut(key)
        outer.addLayout(bar)
        outer.addWidget(rule())
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setAlignment(Qt.AlignCenter)
        outer.addWidget(scroll)
        panel=QWidget()
        panel.setMaximumWidth(1060)
        scroll.setWidget(panel)
        layout=QVBoxLayout(panel)
        layout.setContentsMargins(38,28,38,28)
        layout.setSpacing(0)
        layout.addStretch()
        brand=QHBoxLayout()
        brand.addStretch()
        mark=QLabel()
        logo=QPixmap(150,132)
        logo.fill(QColor("#131313"))
        painter=QPainter(logo)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setCompositionMode(QPainter.CompositionMode_Lighten)
        painter.drawPixmap(-22,-29,194,194,w.windowIcon().pixmap(194,194))
        painter.end()
        mark.setPixmap(logo)
        brand.addWidget(mark)
        brand.addWidget(text(" Chat-IDE",48,True))
        brand.addStretch()
        layout.addLayout(brand)
        layout.addSpacing(36)
        columns=QHBoxLayout()
        columns.setSpacing(42)
        start=QVBoxLayout()
        start.setSpacing(8)
        start.addWidget(text("Start",23,True))
        start.addSpacing(10)
        for kind,title,fn in [("new","New Project",self.create_project),
                ("folder","Open Folder",w.folder),("file","Open File",w.open_file),
                ("clone","Clone Repository",self.clone)]:
            btn=action(title,fn,"launch")
            glyph=QLabel(btn)
            glyph.setPixmap(symbol(kind))
            glyph.setStyleSheet("background:transparent")
            glyph.setGeometry(10,6,32,32)
            start.addWidget(btn)
        start.addSpacing(9)
        self.generate=action("✦   Create with AI",lambda:self.create_project(True),"generate")
        start.addWidget(self.generate)
        start.addStretch()
        columns.addLayout(start,4)
        columns.addWidget(rule(True))
        right=QVBoxLayout()
        right.addWidget(text("Recent Projects",23,True),0,Qt.AlignTop)
        right.addSpacing(12)
        self.list=QScrollArea()
        self.list.setWidgetResizable(True)
        self.list.setMinimumHeight(232)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        right.addWidget(self.list,1)
        columns.addLayout(right,6)
        layout.addLayout(columns)
        layout.addSpacing(38)
        layout.addWidget(rule())
        layout.addSpacing(20)
        links=QHBoxLayout()
        links.addStretch()
        links.addWidget(text("ChatGPT",13,True))
        self.login=action("Sign in",w.login_clicked)
        links.addWidget(self.login)
        links.addWidget(text("    │    "))
        links.addWidget(text("Ollama",13,True))
        self.local=action("Checking…",w.refresh)
        links.addWidget(self.local)
        links.addStretch()
        layout.addLayout(links)
        self.resume=QCheckBox("Restore last project on startup")
        self.resume.setStyleSheet("QCheckBox {font-size:12pt; spacing:10px} "
                                 "QCheckBox::indicator {width:15px;height:15px;border:1px solid #aaa;border-radius:3px} "
                                 "QCheckBox::indicator:checked {background:#eee;border:3px double #333}")
        self.resume.setChecked(w.resume_last)
        self.resume.toggled.connect(self.toggle_resume)
        layout.addSpacing(20)
        layout.addWidget(self.resume,0,Qt.AlignHCenter)
        layout.addStretch()
        outer.addWidget(rule())

    def toggle_resume(self,on):
        self.w.resume_last=on
        self.w.write_session()

    def connections(self):
        w=self.w
        self.login.setText("Cancel sign-in" if w.login_stop else
                           "Disconnect" if w.allow.isChecked() else "[ Sign in ]")
        self.login.setToolTip(w.cloud_state.text())
        self.local.setText("●  Available" if w.locals else "Checking…" if w.checking else "Refresh")
        self.local.setToolTip(w.local_state.text())

    def clear_recent(self):
        self.w.recent.clear()
        self.w.pins.clear()
        self.w.last_root=""
        self.w.write_session()
        self.update_recent()

    def pin(self,key):
        pins=self.w.pins
        if key in pins:
            pins.remove(key)
        else:
            pins.insert(0,key)
        self.w.write_session()
        self.update_recent()

    def remove(self,key):
        w=self.w
        w.recent.remove(key)
        if key in w.pins:
            w.pins.remove(key)
        if w.last_root==key:
            w.last_root=""
        w.write_session()
        self.update_recent()

    def update_recent(self):
        w=self.w
        widget=QWidget()
        rows=QVBoxLayout(widget)
        rows.setContentsMargins(0,0,8,0)
        rows.setSpacing(6)
        if not w.recent:
            rows.addWidget(text("Projects you open will appear here.",12))
            rows.addWidget(action("Open Example Project",lambda:w.enter_project(self.base/"inventory-app")))
        for key in w.pins+[k for k in w.recent if k not in w.pins]:
            path=Path(key)
            item=QHBoxLayout()
            b=action("",lambda p=path:w.enter_project(p),"recent")
            b.setAccessibleName(key)
            b.setToolTip(key)
            stack=QVBoxLayout(b)
            folder=QLabel(b)
            folder.setPixmap(symbol("folder"))
            folder.setGeometry(10,15,32,32)
            folder.setStyleSheet("background:transparent")
            stack.setContentsMargins(48,6,8,6)
            stack.setSpacing(1)
            for value,size,weight in [(path.name or key,14,True),(key,11,False)]:
                label=text(value,size,weight)
                label.setMinimumWidth(0)
                label.setAttribute(Qt.WA_TransparentForMouseEvents)
                label.setText(label.fontMetrics().elidedText(value,Qt.ElideMiddle,315))
                stack.addWidget(label)
            label.setStyleSheet("color:#bcbcbc; font:11pt 'Segoe UI'")
            item.addWidget(b,1)
            pin=action("\ue77a" if key in w.pins else "\ue718",lambda k=key:self.pin(k),"icon")
            pin.setToolTip("Unpin" if key in w.pins else "Pin project")
            item.addWidget(pin)
            remove=action("×",lambda k=key:self.remove(k))
            remove.setToolTip("Remove from recent projects")
            item.addWidget(remove)
            rows.addLayout(item)
        rows.addStretch()
        self.list.setWidget(widget)

    def create_project(self,ai=False):
        w=self.w
        dialog=QDialog(self)
        dialog.setWindowTitle("Create with AI" if ai else "New Project")
        dialog.setMinimumWidth(480)
        form=QVBoxLayout(dialog)
        name=QLineEdit()
        name.setPlaceholderText("Project name")
        form.addWidget(name)
        location=QLineEdit(str(Path.home()))
        row=QHBoxLayout()
        row.addWidget(location)
        def browse():
            folder=QFileDialog.getExistingDirectory(dialog,"Project location",location.text())
            if folder:
                location.setText(folder)
        row.addWidget(action("Browse…",browse))
        form.addLayout(row)
        if ai:
            prompt=QPlainTextEdit()
            prompt.setPlaceholderText("Describe the Python app to generate in main.py")
            form.addWidget(prompt)
            model=QComboBox()
            model.addItems(w.locals+(w.cloud if w.allow.isChecked() else []))
            form.addWidget(model)
            form.addWidget(QLabel("Review the proposed edit before saving. Codex uses ChatGPT quota."))
        env=QCheckBox("Open Python environment setup after creation")
        form.addWidget(env)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Generate" if ai else "Create")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addWidget(buttons)
        while dialog.exec():
            parent=Path(location.text().strip())
            leaf=name.text().strip()
            if not parent.is_absolute() or not parent.is_dir() or not leaf or leaf in (".","..") or Path(leaf).name!=leaf or ":" in leaf or leaf.endswith("."):
                w.warn("Choose an existing location and a new folder name.")
                continue
            if ai and (not prompt.toPlainText().strip() or not model.currentText() or
                       model.currentText() not in w.locals+w.cloud):
                w.warn("Enter a description and choose an available model. Refresh connections if needed.")
                continue
            folder=parent/leaf
            try:
                folder.mkdir()
                with (folder/"main.py").open("x",encoding="utf-8"):
                    pass
            except OSError as exc:
                w.warn(exc)
                continue
            if not w.enter_project(folder):
                return
            w.open_file(folder/"main.py")
            if env.isChecked():
                w.environments_dialog()
            if ai:
                w.models.setCurrentText(model.currentText())
                if w.models.currentText()!=model.currentText():
                    return w.warn("The selected model is no longer available.")
                w.ask(prompt.toPlainText().strip(),"Edit")
            return

    def clone(self):
        git=shutil.which("git.exe")
        if not git:
            return self.w.warn("Install Git for Windows to clone a repository.")
        url,ok=QInputDialog.getText(self,"Clone Repository","Trusted HTTPS repository URL")
        if not ok:
            return
        try:
            parts=urlsplit(url)
            if parts.scheme!="https" or not parts.hostname or parts.username is not None or parts.query or parts.fragment:
                raise ValueError()
        except ValueError:
            return self.w.warn("Enter an HTTPS URL without embedded credentials or query parameters.")
        parent=QFileDialog.getExistingDirectory(self,"Choose parent folder")
        if not parent:
            return
        name=parts.path.rstrip("/").split("/")[-1].removesuffix(".git")
        target=Path(parent)/name
        if not name or Path(name).name!=name or ":" in name or target.exists():
            return self.w.warn("Choose a location where the destination does not exist.")
        job=self.clone_job=QProcess(self)
        env=QProcessEnvironment.systemEnvironment()
        env.insert("GIT_TERMINAL_PROMPT","0")
        env.insert("GCM_INTERACTIVE","never")
        job.setProcessEnvironment(env)
        self.setEnabled(False)
        self.w.statusBar().showMessage("Cloning repository…")
        def done(*args):
            if self.clone_job is not job:
                return
            self.clone_job=None
            self.setEnabled(True)
            self.w.statusBar().clearMessage()
            if job.error()==QProcess.FailedToStart or job.exitCode()!=0 or not target.is_dir():
                self.w.warn("Clone failed. Check the URL, Git access and destination.")
            else:
                self.w.enter_project(target)
            job.deleteLater()
        job.finished.connect(done)
        job.errorOccurred.connect(lambda err:done() if err==QProcess.FailedToStart else None)
        job.start(git,["clone","--",url,str(target)])


    def stop_clone(self):
        job=self.clone_job
        if job:
            self.clone_job=None
            job.kill()
            job.waitForFinished(1500)
