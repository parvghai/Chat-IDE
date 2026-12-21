"""Project-scoped AI context and opt-in Python dependency setup."""
import ast
import os
from pathlib import Path
import re
import sys
import tomllib

from PySide6.QtCore import QEventLoop, QProcess, QProcessEnvironment, QTimer, Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QFileDialog, QDialogButtonBox, QMessageBox, QProgressDialog)

SKIP={"__pycache__","node_modules","venv","env","dist","build","runtime","tools","site-packages"}
TEXT={".py",".pyi",".md",".txt",".toml",".css",".html",".js",".ts",".qss",".csv"}
PRIVATE=re.compile(r"(^|[._-])(auth|credentials?|tokens?|secrets?|passwords?|private|keys?|cookies?)([._-]|$)",re.I)


def project_files(root):
    """List names only. Contents are read on submission for selected files."""
    scanned=0
    for folder,dirs,files in os.walk(root):
        dirs[:]=sorted(d for d in dirs if not d.startswith(".") and d.lower() not in SKIP and not PRIVATE.search(d)
                       and not (Path(folder)/d).is_symlink() and not (Path(folder)/d).is_junction()
                       and not (Path(folder)/d/"pyvenv.cfg").exists())
        for name in sorted(files):
            scanned+=1
            if scanned>5000:
                return
            path=Path(folder)/name
            if (not name.startswith(".") and not PRIVATE.search(name)
                    and path.suffix.lower() in TEXT and not path.is_symlink()):
                yield path.relative_to(root)


def read_context(root,names,editors):
    buffers={e.path:e for e in editors if e.path}
    if len(names)>8:
        raise ValueError("Choose at most eight context files.")
    blocks=[]
    for name in names:
        path=root/name
        if (name.is_absolute() or path.resolve()!=path or not path.is_relative_to(root)
                or ".." in name.parts or path.suffix.lower() not in TEXT
                or any(p.startswith(".") or PRIVATE.search(p) or ":" in p for p in name.parts)
                or any(p.lower() in SKIP for p in name.parts[:-1])):
            raise ValueError("Context file is outside the selection or is private.")
        if not path.is_file() or path.stat().st_size>100_000:
            raise ValueError(f"Choose an existing text file below 100 KB instead of {name}.")
        data=buffers[path].toPlainText() if path in buffers else path.read_text(encoding="utf-8-sig")
        if "\0" in data:
            raise ValueError("Binary context files are unsupported.")
        blocks.append(f"File {name.as_posix()}\n{data}")
    result="\n\n".join(blocks)
    if len(result)>12000:
        raise ValueError("Select fewer context files. The combined limit is 12,000 characters.")
    return result


def referenced_files(task):
    """Explicit @module.py and @"folder with spaces/file.py" references."""
    refs=re.findall(r'(?<!\S)@(?:"([^"\n]+)"|([^\s,;!?]+))',task)
    return list(dict.fromkeys(Path(quoted or plain.rstrip(".")) for quoted,plain in refs
                              if Path(quoted or plain.rstrip(".")).suffix.lower() in TEXT))


def choose_context(w):
    dialog=QDialog(w)
    dialog.setWindowTitle("AutoPilot · Project context")
    dialog.resize(580,520)
    layout=QVBoxLayout(dialog)
    label=QLabel()
    label.setWordWrap(True)
    label.setTextFormat(Qt.PlainText)
    layout.addWidget(label)
    choices=QListWidget()
    layout.addWidget(choices)
    current=w.context_root
    def load(folder):
        nonlocal current
        current=folder.resolve()
        label.setText(str(current))
        choices.clear()
        for name in project_files(current):
            item=QListWidgetItem(name.as_posix(),choices)
            item.setCheckState(Qt.Checked if current==w.context_root and name in w.context_files else Qt.Unchecked)
        if not choices.count():
            label.setText(str(current)+"\nNo supported source or text files found.")
    def browse():
        path=QFileDialog.getExistingDirectory(dialog,"Choose a context folder",str(current))
        if path:
            load(Path(path))
    load(current)
    for title,fn in [("Choose another folder…",browse),("Use active project",lambda:load(w.root)),
                     ("Clear selection",lambda:[choices.item(i).setCheckState(Qt.Unchecked) for i in range(choices.count())])]:
        btn=QPushButton(title)
        btn.clicked.connect(lambda checked=False,f=fn:f())
        layout.addWidget(btn)
    note=QLabel("Select up to 8 files for Ask or Edit. Selected files include unsaved edits. "
                "Check for secrets before sharing. Team uses its own selection.")
    note.setWordWrap(True)
    layout.addWidget(note)
    buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    while dialog.exec():
        selected=[Path(choices.item(i).text()) for i in range(choices.count())
                  if choices.item(i).checkState()==Qt.Checked]
        try:
            read_context(current,selected,w.all_editors())
        except (ValueError,OSError) as exc:
            w.warn(exc)
            continue
        if (w.context_root,w.context_files)!=(current,selected):
            w.history.clear()
        w.context_root=current
        w.context_files=selected
        w.context_button.setText(f"Context · {len(selected)} files" if selected else "+  Project files")
        w.context_button.setToolTip(str(current)+"\n"+"\n".join(map(str,selected)))
        return


# Do not turn arbitrary imports (including typos and private modules) into downloads.
PACKAGES={name:name for name in (
    "requests numpy pandas scipy matplotlib seaborn flask django fastapi uvicorn "
    "pydantic pygame pytest httpx rich click beautifulsoup4 sqlalchemy openpyxl "
    "plotly streamlit polars pillow tqdm dateutil sympy aiohttp colorama typer "
    "jinja2 torch transformers networkx psutil customtkinter pyqt6 pyside6"
).split()}
PACKAGES.update(PIL="Pillow",cv2="opencv-python",bs4="beautifulsoup4",yaml="PyYAML",
                sklearn="scikit-learn",dotenv="python-dotenv",dateutil="python-dateutil",
                PySide6="PySide6",PyQt6="PyQt6",docx="python-docx",serial="pyserial")
SPEC=re.compile(r"([a-zA-Z0-9][a-zA-Z0-9._-]*)(?:\[[\w.,-]+\])?(?:\s*(?:===|==|~=|!=|>=|<=|>|<)\s*[\w.*+!-]+(?:\s*,\s*(?:==|~=|!=|>=|<=|>|<)\s*[\w.*+!-]+)*)?")
def canonical(name):
    return re.sub("[-_.]+","-",name.lower())


def dependencies(root,paths,buffers=None):
    buffers=buffers or {}
    declared=[]
    unsupported=[]
    for name in ("requirements.txt","pyproject.toml"):
        path=root/name
        if not path.is_file():
            continue
        if path.resolve()!=path or path.stat().st_size>256000:
            raise ValueError("Inspect the dependency file manually before installing.")
        data=path.read_text(encoding="utf-8-sig")
        if name=="requirements.txt":
            entries=[line.partition("#")[0].strip() for line in data.splitlines()]
        else:
            project=tomllib.loads(data).get("project",{})
            entries=project.get("dependencies",[]) if isinstance(project,dict) else None
        if not isinstance(entries,list) or not all(isinstance(s,str) for s in entries):
            raise ValueError("Invalid project dependencies.")
        for spec in entries:
            if not spec:
                continue
            if not SPEC.fullmatch(spec):
                unsupported.append(name)
            else:
                declared.append(spec)
    declared=list(dict.fromkeys(declared))
    if unsupported:
        raise ValueError("Review unsupported dependencies in "+", ".join(sorted(set(unsupported)))+
                         ". Automatic setup accepts package names and version constraints only.")
    names={canonical(SPEC.fullmatch(x)[1]) for x in declared}
    queue=list(paths)
    seen=set()
    missing=set()
    while queue and len(seen)<150:
        path=queue.pop()
        if path in seen or not path.resolve().is_relative_to(root) or (path not in buffers and not path.is_file()):
            continue
        seen.add(path)
        if path.suffix!=".py" or (path not in buffers and path.stat().st_size>2_000_000):
            continue
        try:
            tree=ast.parse(buffers[path] if path in buffers else path.read_text(encoding="utf-8-sig"))
        except (SyntaxError,UnicodeError,RecursionError):
            continue
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                modules=[a.name for a in node.names]
            elif isinstance(node,ast.ImportFrom):
                modules=[node.module] if node.module else [a.name for a in node.names]
            else:
                continue
            for mod in modules:
                top=mod.split(".")[0]
                if top in sys.stdlib_module_names:
                    continue
                local=False
                for folder in dict.fromkeys((path.parent,root,root/"src")):
                    if (folder/(top+".py")).is_file() or (folder/top).is_dir():
                        local=True
                        child=folder.joinpath(*mod.split("."))
                        queue.extend([folder/top/"__init__.py",child.with_suffix(".py"),child/"__init__.py"])
                        break
                if local or (isinstance(node,ast.ImportFrom) and node.level):
                    continue
                package=PACKAGES.get(top)
                if package and canonical(package) not in names:
                    declared.append(package)
                    names.add(canonical(package))
                elif not package and canonical(top) not in names:
                    missing.add(top)
    return declared,sorted(missing)


def install_step(w,python,args,title):
    proc=QProcess()
    proc.setWorkingDirectory(str(w.root))
    env=QProcessEnvironment.systemEnvironment()
    for key in env.keys():
        if key.upper().startswith(("PIP_","PYTHON","CODEX_","OPENAI_","CHATGPT_","GITHUB_","GH_")):
            env.remove(key)
    env.insert("PIP_CONFIG_FILE",os.devnull)
    proc.setProcessEnvironment(env)
    proc.setProcessChannelMode(QProcess.MergedChannels)
    progress=QProgressDialog(title,"Cancel",0,0,w)
    progress.setWindowModality(Qt.WindowModal)
    progress.setMinimumDuration(0)
    progress.setWindowTitle("Project dependencies")
    loop=QEventLoop()
    proc.finished.connect(loop.quit)
    proc.errorOccurred.connect(loop.quit)
    progress.canceled.connect(proc.kill)
    timeout=QTimer(singleShot=True,interval=180000)
    timeout.timeout.connect(proc.kill)
    timeout.start()
    proc.start(str(python),["-I",*args])
    if proc.state()!=QProcess.NotRunning:
        loop.exec()
    progress.close()
    output=bytes(proc.readAllStandardOutput()).decode("utf-8","replace")
    w.log(output[-4000:])
    if proc.state()!=QProcess.NotRunning:
        proc.kill()
        proc.waitForFinished()
    if proc.error()==QProcess.FailedToStart or proc.exitStatus()!=QProcess.NormalExit or proc.exitCode()!=0:
        w.console.show()
        w.warn("Dependency setup stopped. See the terminal for details.")
        return False
    return True


def prepare(w,paths,manual=False,buffers=None):
    if w.standalone:
        if manual:
            w.warn("Open the project folder to manage its dependencies.")
        return not manual
    try:
        specs,unknown=dependencies(w.root,paths,buffers)
    except (OSError,ValueError) as exc:
        if manual:
            w.warn(exc)
            return False
        return QMessageBox.question(w,"Dependency setup",str(exc)+"\nRun without setup?",
                        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    if unknown:
        w.log("Check imports manually or declare their distributions in requirements.txt: "+", ".join(unknown))
        w.statusBar().showMessage("Check unresolved imports in the terminal: "+", ".join(unknown[:4]),8000)
    if len(specs)>150 or sum(map(len,specs))>10000:
        w.warn("This dependency list is too large for automatic setup. Review it in the terminal.")
        return False
    if not specs:
        if manual:
            w.warn("No supported dependencies detected. Check the terminal for unknown imports.")
        return True
    key=(w.root,w.python,tuple(specs))
    if not manual and key==w.prepared and w.python.is_file():
        return True
    env=w.root/".venv"
    selected=w.python.parent.parent
    if selected.is_relative_to(w.root) and (selected/"pyvenv.cfg").is_file():
        env=selected
    python=env/"Scripts"/"python.exe"
    if env.resolve()!=env or not python.resolve().is_relative_to(w.root) or (
            env.exists() and not ((env/"pyvenv.cfg").is_file() and python.is_file())):
        return QMessageBox.question(w,"Dependency setup","The existing .venv path cannot be used. "
                    "Continue without installing?",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    question=QMessageBox(w)
    question.setWindowTitle("Set up project dependencies")
    question.setTextFormat(Qt.PlainText)
    question.setText("Install these packages and their dependencies from PyPI into "+str(env)+"?\n\n"+
                     "\n".join(specs[:10])+("\nSee details for the complete list." if len(specs)>10 else "")+
                     "\n\nOnly install trusted packages. This will switch the project interpreter.")
    if len(specs)>10:
        question.setDetailedText("\n".join(specs))
    install=question.addButton("Install and continue",QMessageBox.AcceptRole)
    skip=question.addButton("Skip setup",QMessageBox.DestructiveRole)
    question.addButton(QMessageBox.Cancel)
    question.setDefaultButton(QMessageBox.Cancel)
    question.exec()
    if question.clickedButton()==skip:
        return True
    if question.clickedButton()!=install:
        return False
    if not env.exists() and not install_step(w,w.python,["-m","venv",str(env)],"Creating project environment…"):
        return False
    if not install_step(w,python,["-m","pip","--no-input","--disable-pip-version-check","install",
                         "--only-binary=:all:","--index-url","https://pypi.org/simple",*specs],
                         "Installing project dependencies…"):
        return False
    w.choose_python(python)
    w.prepared=(w.root,w.python,tuple(specs))
    return True


def after_edit(w,editors):
    if not w.in_project or w.standalone or w.proc.state()!=QProcess.NotRunning:
        return
    buffers={e.path or w.root/f"__untitled_{id(e)}.py":e.toPlainText() for e in editors
             if not e.path or e.path.is_relative_to(w.root)}
    if buffers:
        prepare(w,list(buffers),buffers=buffers)
