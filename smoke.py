"""Exercise the actual widgets with local inference only."""
import time
from PySide6.QtTest import QTest
from main import *
sys.stdout.reconfigure(encoding="utf-8")

app = create()
w = Window(example=True)
w.setAttribute(Qt.WA_DontShowOnScreen)
w.show()
w.warn = lambda e: print("warning",e)
def wait_for(predicate):
    deadline = time.monotonic()+120
    while not predicate():
        app.processEvents()
        time.sleep(.02)
        assert time.monotonic()<deadline

wait_for(lambda:not w.checking)
print(w.locals,w.cloud,flush=True)
assert w.locals and not w.allow.isChecked()
w.run(True)
wait_for(lambda:w.proc.state()==QProcess.NotRunning)
print(w.out.toPlainText())
assert w.proc.exitCode()==0
e = w.editor()
original = e.toPlainText()
e.moveCursor(QTextCursor.End)
e.insertPlainText("\n#Prompt Define a function add(a,b) that returns their sum")
QTest.keyClick(e,Qt.Key_Return)
wait_for(lambda:not w.busy)
print(w.trace.text(),w.response[:250])
assert w.pending
app.processEvents()
w.grab().save(str(BASE/"preview.png"))
w.resolve(False)
assert e.toPlainText().endswith("their sum")
e.document().setModified(False)
w.close()
