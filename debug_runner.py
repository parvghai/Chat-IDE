"""Child process for the desktop debugger. Control messages use inherited stdio."""
import bdb
import json
from pathlib import Path
import reprlib
import sys
import tokenize
import traceback


class Debugger(bdb.Bdb):
    def __init__(self, path, config):
        super().__init__()
        self.target = self.canonic(str(path))
        self.marker = config["marker"]
        self.first = True
        self.breaks_from_ui(config["breaks"])

    def breaks_from_ui(self, points):
        self.clear_all_breaks()
        for filename,lines in points.items():
            for n in lines:
                self.set_break(filename,n)

    def user_line(self,frame):
        filename = self.canonic(frame.f_code.co_filename)
        if self.first:
            if filename!=self.target:
                return
            self.first = False
            if self.breaks and not self.get_break(filename,frame.f_lineno):
                self.set_continue()
                return
        if filename.startswith("<") or not Path(filename).is_file():
            self.set_step()
            return
        stack = []
        f = frame
        while f and f is not self.botframe:
            stack.append(f"{f.f_code.co_name} · {Path(f.f_code.co_filename).name}:{f.f_lineno}")
            f=f.f_back
        values = {}
        for key,value in list(frame.f_locals.items())[:150]:
            if key.startswith("__"):
                continue
            try:
                values[key]=reprlib.repr(value)
            except Exception:
                values[key]="<unavailable>"
        data = dict(path=filename,line=frame.f_lineno,stack=stack,values=values)
        print("\n"+self.marker+json.dumps(data),file=sys.__stderr__,flush=True)
        line = sys.__stdin__.readline()
        if not line:
            self.set_quit()
            return
        msg=json.loads(line)
        self.breaks_from_ui(msg["breaks"])
        action=msg["action"]
        if action=="over":
            self.set_next(frame)
        elif action=="into":
            self.set_step()
        elif action=="out":
            self.set_return(frame)
        elif action=="continue":
            self.set_continue()
        else:
            self.set_quit()


if __name__=="__main__":
    script=Path(sys.argv[1]).resolve()
    config=json.loads(sys.argv[2])
    sys.argv=[str(script)]
    sys.path.insert(0,str(script.parent))
    scope=dict(__file__=str(script),__name__="__main__",__package__=None,__spec__=None)
    with tokenize.open(script) as fh:
        code=compile(fh.read(),str(script),"exec")
    Debugger(script,config).run(code,scope,scope)
