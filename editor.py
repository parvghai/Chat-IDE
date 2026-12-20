import re
from PySide6.QtCore import Qt, QRect, Signal, QEvent
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit, QToolTip


class PythonColors(QSyntaxHighlighter):
    def highlightBlock(self, text):
        for m in re.finditer(r"""#.*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:class|def|from|import|if|else|for|in|return|while|with|try|except|raise|as|yield|async|await|and|or|not|None|True|False)\b|\b\d+\b""", text):
            fmt = QTextCharFormat()
            if m[0][0] in "#'\"":
                fmt.setForeground(QColor("#bdbdbd"))
                fmt.setFontItalic(m[0].startswith("#"))
            else:
                fmt.setFontWeight(QFont.Weight.Bold)
                fmt.setForeground(QColor("#ffffff"))
            self.setFormat(m.start(), len(m[0]), fmt)


class Gutter(QWidget):
    def mousePressEvent(self,event):
        e=self.parent()
        e.toggle_break(e.cursorForPosition(event.position().toPoint()).blockNumber()+1)

    def paintEvent(self, event):
        e = self.parent()
        p = QPainter(self)
        p.setFont(e.font())
        p.setPen(QColor("#929292"))
        b = e.firstVisibleBlock()
        while b.isValid():
            y = int(e.blockBoundingGeometry(b).translated(e.contentOffset()).top())
            if y > self.height():
                break
            n = b.blockNumber()+1
            if n in e.breaks:
                p.setBrush(QColor("#e6e6e6"))
                p.drawEllipse(3,y+4,10,10)
            if n==e.paused:
                p.drawText(14,y+e.fontMetrics().ascent(),"▶")
            p.drawText(QRect(0,y,self.width()-14,e.fontMetrics().height()), Qt.AlignRight, str(b.blockNumber()+1))
            b = b.next()


class Editor(QPlainTextEdit):
    prompt = Signal(str, int, int)
    typed = Signal()
    dismiss = Signal()
    acceptLine = Signal()

    def __init__(self, path, source):
        super().__init__()
        self.ghost = ""
        self.has_hint = False
        self.path = path
        self.breaks = set()
        self.paused = None
        self.issues = []
        self.marks = []
        self.setObjectName("code")
        self.setFont(QFont("Consolas", 12))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance("    "))
        self.gutter = Gutter(self)
        self.gutter.setToolTip("Click to toggle a breakpoint (F9)")
        self.setViewportMargins(54,0,0,0)
        self.updateRequest.connect(lambda *_: self.gutter.update())
        self.colors = PythonColors(self.document())
        self.setPlainText(source)
        self.document().setModified(False)
        self.cursorPositionChanged.connect(self.mark)
        self.textChanged.connect(self.clear_diagnostics)
        self.mark()

    def toggle_break(self,n):
        self.breaks.symmetric_difference_update({n})
        self.gutter.update()

    def clear_diagnostics(self):
        if self.issues:
            self.diagnose([])

    def diagnose(self,items):
        self.issues = [i for i in items if i.get("severity",1)<=2]
        self.marks = []
        for issue in self.issues[:250]:
            s = QTextEdit.ExtraSelection()
            s.cursor=self.textCursor()
            for k,mode in [("start",QTextCursor.MoveAnchor),("end",QTextCursor.KeepAnchor)]:
                at=issue["range"][k]
                b=self.document().findBlockByNumber(at["line"])
                if b.isValid():
                    s.cursor.setPosition(b.position()+min(at["character"],b.length()-1),mode)
            if not s.cursor.hasSelection():
                s.cursor.movePosition(QTextCursor.PreviousCharacter,QTextCursor.KeepAnchor)
            s.format.setUnderlineStyle(QTextCharFormat.WaveUnderline)
            s.format.setUnderlineColor(QColor("#ed9292" if issue.get("severity")==1 else "#d7c69a"))
            self.marks.append(s)
        self.mark()

    def viewportEvent(self,event):
        if event.type()==QEvent.ToolTip:
            n=self.cursorForPosition(event.pos()).blockNumber()
            notes=[i["message"] for i in self.issues if i["range"]["start"]["line"]==n]
            if notes:
                QToolTip.showText(event.globalPos(),"\n".join(notes),self)
                return True
        return super().viewportEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.gutter.setGeometry(0,self.viewport().y(),54,self.viewport().height())

    def mark(self):
        if self.isReadOnly():
            return
        s = QTextEdit.ExtraSelection()
        s.cursor = self.textCursor()
        s.cursor.clearSelection()
        s.format.setBackground(QColor("#1d1d1d"))
        s.format.setProperty(s.format.Property.FullWidthSelection, True)
        self.setExtraSelections([s,*self.marks])

    def paintEvent(self,ev):
        super().paintEvent(ev)
        if self.ghost:
            p = QPainter(self.viewport())
            p.setFont(self.font())
            p.setPen(QColor("#939393"))
            rect = self.cursorRect()
            p.drawText(rect.left()+1,rect.top()+self.fontMetrics().ascent(),self.ghost)
            p.end()

    def keyPressEvent(self, ev):
        if not self.isReadOnly():
            if ev.key()==Qt.Key_Escape:
                self.dismiss.emit()
                return
            if ev.key() == Qt.Key_Tab and not ev.modifiers():
                if self.has_hint:
                    self.acceptLine.emit()
                    return
                self.insertPlainText("    ")
                return
            if ev.key() in (Qt.Key_Return,Qt.Key_Enter) and not ev.modifiers():
                c = self.textCursor()
                line = c.block().text()
                m = re.match(r"\s*#prompt\s+(.+)",line,re.I)
                if m:
                    self.prompt.emit(m[1],c.block().position(),c.block().position()+c.block().length()-1)
                    return
                before = line[:c.positionInBlock()]
                self.insertPlainText("\n"+re.match(r"\s*",before)[0]+("    " if before.rstrip().endswith(":") else ""))
                return
        super().keyPressEvent(ev)
        if not self.isReadOnly() and ev.text() and ev.text().isprintable() and not ev.modifiers() & (Qt.ControlModifier|Qt.AltModifier):
            self.typed.emit()

