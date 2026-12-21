import keyword
import re
from PySide6.QtCore import Qt, QRect, Signal, QEvent
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit, QToolTip


class PythonColors(QSyntaxHighlighter):
    colors={"comment":"#6a9955","string":"#ce9178","number":"#b5cea8",
            "control":"#c586c0","keyword":"#569cd6","type":"#4ec9b0",
            "function":"#dcdcaa","name":"#9cdcfe","decorator":"#dcdcaa"}
    tokens=re.compile(
        r"(?P<comment>#.*)|(?P<string>(?i:\b(?:r|b|u|rb|br|fr|rf|f))?(?:\"\"\"|'{3}|\"(?:\\.|[^\"\\])*\"?|'(?:\\.|[^'\\])*'?))"
        r"|(?P<number>\b(?:0[xX][\da-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\d[\d_]*(?:\.\d*)?(?:[eE][+-]?\d+)?j?)\b)"
        r"|(?P<decorator>@[a-zA-Z_]\w*)|(?P<name>\b[^\W\d]\w*)")
    control=set("from import as if elif else for while return yield try except raise with break continue finally pass match case assert".split())

    def highlightBlock(self,text):
        self.setCurrentBlockState(0)
        if len(text)>16000:
            return
        offsets=None
        if any(ord(ch)>0xffff for ch in text):
            offsets=[0]
            for ch in text:
                offsets.append(offsets[-1]+1+(ord(ch)>0xffff))
        def paint(start,end,kind):
            # Python indices count Unicode characters, Qt uses UTF-16 offsets.
            if offsets:
                start,end=offsets[start],offsets[end]
            self.setFormat(start,end-start,QColor(self.colors[kind]))
        pos=0
        state=self.previousBlockState()
        quotes=("",'"'*3,"'"*3)
        if state in (1,2):
            end=text.find(quotes[state])
            if end<0:
                paint(0,len(text),"string")
                self.setCurrentBlockState(state)
                return
            pos=end+3
            paint(0,pos,"string")
        previous=""
        while match:=self.tokens.search(text,pos):
            word=match[0]
            kind=match.lastgroup
            pos=match.end()
            if kind=="string" and word.endswith(quotes[1:]):
                state=quotes.index(word[-3:])
                end=text.find(quotes[state],pos)
                if end<0:
                    pos=len(text)
                    self.setCurrentBlockState(state)
                else:
                    pos=end+3
            elif kind=="name":
                if word in self.control:
                    kind="control"
                elif keyword.iskeyword(word) or word in ("self","cls"):
                    kind="keyword"
                elif previous=="class" or word in ("int","float","list","set","dict","tuple","str","bool","bytes","object"):
                    kind="type"
                elif previous=="def" or text.startswith("(",pos):
                    kind="function"
            paint(match.start(),pos,kind)
            previous=word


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
                p.setBrush(QColor("#e45a50"))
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
        s.format.setBackground(QColor("#282828"))
        s.format.setProperty(s.format.Property.FullWidthSelection, True)
        self.setExtraSelections([s,*self.marks])

    def paintEvent(self,ev):
        super().paintEvent(ev)
        if self.ghost:
            p = QPainter(self.viewport())
            p.setFont(self.font())
            p.setPen(QColor("#969696"))
            rect = self.cursorRect()
            p.drawText(rect.left()+1,rect.top()+self.fontMetrics().ascent(),self.ghost)
            p.end()

    def insertFromMimeData(self,source):
        super().insertFromMimeData(source)
        if not self.isReadOnly() and source.hasText():
            self.typed.emit()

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
        if not self.isReadOnly() and not ev.modifiers() & (Qt.ControlModifier|Qt.AltModifier) and (
                ev.key() in (Qt.Key_Backspace,Qt.Key_Delete) or (ev.text() and ev.text().isprintable())):
            self.typed.emit()

