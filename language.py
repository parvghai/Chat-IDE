"""Local Pyright language server transport using the LSP stdio protocol."""
import json
from pathlib import Path
import re
import shutil
from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, QUrl, Qt, QStringListModel, QEvent
from PySide6.QtWidgets import QCompleter
from PySide6.QtGui import QTextCursor


class Language(QObject):
    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.readyReadStandardError.connect(self.proc.readAllStandardError)
        self.proc.errorOccurred.connect(lambda *_: self.w.analysis_label.setText("Pyright offline"))
        self.sync = QTimer(self,singleShot=True,interval=300)
        self.sync.timeout.connect(self.update)
        self.suggest = QTimer(self,singleShot=True,interval=190)
        self.suggest.timeout.connect(self.complete)
        self.popup = QCompleter(self)
        self.popup.setCaseSensitivity(Qt.CaseInsensitive)
        self.model = QStringListModel(self)
        self.popup.setModel(self.model)
        self.popup.popup().installEventFilter(self)
        self.popup.activated[str].connect(self.insert)
        self.serial = 0
        self.state = {}
        self.ready = False
        self.buffer = b""
        self.pending = None
        w.tabs.currentChanged.connect(self.switched)

    def start(self):
        self.shutdown()
        home = Path(__file__).resolve().parent
        for folder in (home/"tools",home/"build/win/ide-tools/node_modules",home/"node_modules"):
            js = folder/"pyright/langserver.index.js"
            if js.exists():
                break
        node = folder/"node-win-x64/bin/node.exe"
        binary = str(node) if node.exists() else shutil.which("node")
        if not binary or not js.exists():
            self.w.analysis_label.setText("Pyright missing")
            return
        env = QProcessEnvironment.systemEnvironment()
        for key in ("NODE_OPTIONS","NODE_PATH"):
            env.remove(key)
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(str(home))
        self.w.analysis_label.setText("Pyright …")
        self.proc.start(binary,[str(js),"--stdio"])
        root = self.w.root
        self.init_id = self.send("initialize",dict(processId=None,rootUri=root.as_uri(),
            workspaceFolders=[dict(uri=root.as_uri(),name=root.name)],
            capabilities={"workspace":{"configuration":True},"textDocument":{"completion":{"completionItem":{"snippetSupport":False}}}}),True)

    def shutdown(self):
        self.ready = False
        self.state.clear()
        self.pending = None
        self.sync.stop()
        self.suggest.stop()
        self.popup.popup().hide()
        if self.proc.state()!=QProcess.NotRunning:
            self.proc.kill()
            self.proc.waitForFinished(1500)
        self.buffer = b""

    def write(self,msg):
        if self.proc.state()==QProcess.NotRunning:
            return
        data = json.dumps(dict(jsonrpc="2.0",**msg)).encode()
        self.proc.write(f"Content-Length: {len(data)}\r\n\r\n".encode()+data)

    def send(self,method,params,request=False):
        msg = dict(method=method,params=params)
        if request:
            self.serial += 1
            msg["id"]=self.serial
        self.write(msg)
        return self.serial

    def read(self):
        self.buffer += bytes(self.proc.readAllStandardOutput())
        while b"\r\n\r\n" in self.buffer:
            header,body = self.buffer.split(b"\r\n\r\n",1)
            size = int(re.search(rb"Content-Length: *(\d+)",header,re.I)[1])
            if len(body)<size:
                return
            self.buffer = body[size:]
            self.message(json.loads(body[:size]))

    def message(self,msg):
        method = msg.get("method")
        args = msg.get("params",{})
        if "id" in msg and method:
            result = None
            if method=="workspace/configuration":
                config = {"python":{"pythonPath":str(self.w.python)},
                    "python.analysis":{"diagnosticMode":"openFilesOnly","typeCheckingMode":"basic",
                                       "autoSearchPaths":True,"autoImportCompletions":False}}
                result = [config.get(item.get("section"),{}) for item in args["items"]]
            self.write(dict(id=msg["id"],result=result))
        elif method=="textDocument/publishDiagnostics":
            name = QUrl(args["uri"]).toLocalFile()
            for e in self.editors():
                if self.path(e)==Path(name) and e in self.state:
                    uri,rev,text = self.state[e]
                    if args.get("version") in (None,rev) and e.toPlainText()==text:
                        e.diagnose(args.get("diagnostics",[]))
                        self.count()
        elif msg.get("id")==self.init_id:
            self.ready = True
            self.send("initialized",{})
            self.update()
        elif self.pending and self.pending[0]==msg.get("id"):
            _,e,pos,rev = self.pending
            self.pending = None
            if self.w.editor()!=e or not e.hasFocus() or e.has_hint or e.isReadOnly() or e.textCursor().position()!=pos or e.document().revision()!=rev:
                return
            data = msg.get("result") or []
            items = data.get("items",[]) if isinstance(data,dict) else data
            names = list(dict.fromkeys(i["label"] for i in items if i["label"].isidentifier()))
            self.model.setStringList(names)
            self.popup.setWidget(e)
            e.installEventFilter(self)
            self.popup.setCompletionPrefix(self.prefix(e))
            if self.popup.completionCount():
                rect = e.cursorRect()
                rect.setWidth(320)
                self.popup.complete(rect)
                self.popup.popup().setCurrentIndex(self.popup.completionModel().index(0,0))

    def editors(self):
        for i in range(self.w.tabs.count()):
            e = self.w.tabs.widget(i)
            if e!=getattr(self.w,"preview",None) and (not e.path or e.path.suffix.lower()==".py"):
                yield e

    def path(self,e):
        return e.path or self.w.root/f"__untitled_{id(e)}.py"

    def update(self):
        if not self.ready:
            return
        active = list(self.editors())
        for e,(uri,_,_) in list(self.state.items()):
            if e not in active or uri!=self.path(e).as_uri():
                self.send("textDocument/didClose",{"textDocument":{"uri":uri}})
                del self.state[e]
        for e in active:
            uri = self.path(e).as_uri()
            text = e.toPlainText()
            rev = e.document().revision()
            if e not in self.state:
                self.send("textDocument/didOpen",{"textDocument":dict(uri=uri,version=rev,text=text,languageId="python")})
            elif self.state[e][2]!=text:
                self.send("textDocument/didChange",dict(textDocument=dict(uri=uri,version=rev),contentChanges=[{"text":text}]))
            else:
                continue
            self.state[e] = uri,rev,text
        self.count()

    def count(self):
        total = sum(len(e.issues) for e in self.editors())
        self.w.analysis_label.setText(f"Pyright · {total} issue"+("" if total==1 else "s"))

    def switched(self,*args):
        self.pending = None
        self.popup.popup().hide()
        self.suggest.stop()
        self.sync.start()

    def attach(self,e):
        e.textChanged.connect(self.sync.start)
        e.cursorPositionChanged.connect(self.dismiss)
        e.typed.connect(lambda:self.typed(e))

    def dismiss(self):
        self.pending=None
        self.suggest.stop()
        self.popup.popup().hide()

    def eventFilter(self,obj,event):
        if (event.type()==QEvent.KeyPress and event.key()==Qt.Key_Tab
                and event.modifiers()==Qt.NoModifier):
            e=self.w.editor()
            view=self.popup.popup()
            if e and obj in (e,view) and self.popup.widget()==e and view.isVisible():
                if e.has_hint:
                    self.dismiss()
                    self.w.assist.accept()
                    return True
                current=view.currentIndex()
                name=current.data() if current.isValid() else self.popup.currentCompletion()
                if name and not e.isReadOnly():
                    self.dismiss()
                    self.insert(name)
                    e.setFocus()
                    return True
        return super().eventFilter(obj,event)

    def typed(self,e):
        if e==self.w.editor() and not e.has_hint:
            c = e.textCursor()
            if (self.prefix(e) and len(self.prefix(e))>=2) or e.document().characterAt(c.position()-1)==".":
                self.suggest.start()

    def prefix(self,e):
        c = e.textCursor()
        c.movePosition(QTextCursor.StartOfBlock,QTextCursor.KeepAnchor)
        return re.search(r"\w*$",c.selectedText())[0]

    def complete(self):
        e = self.w.editor()
        if not self.ready or not e or e.isReadOnly() or e.has_hint or e not in self.editors():
            return
        e.setFocus()
        self.update()
        c=e.textCursor()
        ident = self.send("textDocument/completion",dict(textDocument={"uri":self.path(e).as_uri()},
            position=dict(line=c.blockNumber(),character=c.positionInBlock())),True)
        self.pending = ident,e,c.position(),e.document().revision()

    def insert(self,name):
        e = self.w.editor()
        if e and not e.isReadOnly() and self.popup.widget()==e and not e.has_hint:
            c = e.textCursor()
            prefix=self.prefix(e)
            if c.hasSelection() or not name.casefold().startswith(prefix.casefold()):
                return
            c.movePosition(QTextCursor.Left,QTextCursor.KeepAnchor,len(prefix))
            c.insertText(name)
            e.setTextCursor(c)
