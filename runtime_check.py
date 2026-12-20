"""Run with the installed private interpreter and a Windows-only PATH."""
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import tkinter as tk
import turtle
import unittest
import venv


def child(queue):
    queue.put((sys.executable, 6 * 7))


class RuntimeTests(unittest.TestCase):
    def test_isolation(self):
        self.assertIsNone(shutil.which("python"))
        self.assertTrue(all(Path(p).resolve().is_relative_to(Path(sys.prefix).resolve()) for p in sys.path if p))
        self.assertTrue(Path(tk.__file__).is_relative_to(sys.prefix))
        self.assertTrue(Path(turtle.__file__).is_relative_to(sys.prefix))

    def test_tk_turtle(self):
        root = tk.Tk()
        root.withdraw()
        try:
            button = tk.Button(root,text="Test",command=lambda:root.title("Ready"))
            button.invoke()
            self.assertEqual(root.title(),"Ready")
            canvas=tk.Canvas(root,width=200,height=200)
            canvas.pack()
            pen=turtle.RawTurtle(canvas)
            pen.speed(0)
            pen.forward(35)
            pen.left(90)
            pen.forward(20)
            root.update()
            self.assertAlmostEqual(pen.xcor(),35)
            self.assertAlmostEqual(pen.ycor(),20)
            self.assertTrue(canvas.find_all())
            print("Tcl/Tk",root.tk.call("info","patchlevel"),root.tk.call("package","provide","Tk"))
        finally:
            root.destroy()

    def test_sqlite(self):
        db=sqlite3.connect(":memory:")
        try:
            db.execute("create table items(n integer)")
            db.execute("insert into items values (?)",(42,))
            self.assertEqual(db.execute("select n from items").fetchone()[0],42)
        finally:
            db.close()

    def test_ssl(self):
        ctx=ssl.create_default_context()
        self.assertTrue(ctx.get_ciphers())
        self.assertEqual(ctx.verify_mode,ssl.CERT_REQUIRED)
        self.assertTrue(ctx.check_hostname)
        print(ssl.OPENSSL_VERSION)

    def test_process(self):
        context=mp.get_context("spawn")
        q=context.Queue()
        p=context.Process(target=child,args=(q,))
        p.start()
        p.join(15)
        self.assertEqual(p.exitcode,0)
        self.assertEqual(q.get(timeout=3),(sys.executable,42))
        q.close()

    def test_pip_and_venv(self):
        subprocess.run([sys.executable,"-I","-m","pip","--version"],check=True)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"my env"
            venv.EnvBuilder(with_pip=True).create(path)
            subprocess.run([str(path/"Scripts/python.exe"),"-I","-c",
              "import sys, pip, tkinter, turtle; assert sys.prefix!=sys.base_prefix;print(pip.__version__)"],check=True)


if __name__=="__main__":
    unittest.main(verbosity=2)
