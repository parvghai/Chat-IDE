"""Local routing and subscription-only Codex transport. No API billing backend."""
import json
from contextlib import nullcontext
import os
from pathlib import Path
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from urllib.parse import urlsplit

HOST = "http://127.0.0.1:11434/api/"
APP_VERSION = "0.5.1"
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def local(path, body=None, timeout=4):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    data = json.dumps(body).encode() if body else None
    return client.open(urllib.request.Request(HOST + path, data, {"Content-Type": "application/json"}), timeout=timeout)


def models():
    with local("tags") as r:
        tags = json.load(r)["models"]
    names = []
    for tag in tags:
        name = tag["name"]
        if "cloud" in name.lower() or tag.get("remote_host") or not tag.get("size"):
            continue
        with local("show", {"model": name}) as r:
            info = json.load(r)
        if not (info.get("remote_host") or info.get("remote_model")) and info.get("model_info"):
            names.append(name)
    return sorted(names, key=lambda x: ("coder" not in x.lower(), x))


def ollama(name, prompt, emit, stop, *, single_line=False):
    if name not in models():
        raise ValueError("Select an installed local model.")
    body = dict(model=name, messages=[dict(role="user", content=prompt)], stream=True,
                options=dict(temperature=0.15, num_predict=2048, num_ctx=8192))
    if single_line:
        body["format"] = {
            "type":"object", "required":["line"], "additionalProperties":False,
            "properties":{"line":{"type":"string","maxLength":500}},
        }
        body["options"].update(temperature=0, num_predict=320)
    with local("chat", body, 180) as r:
        for line in r:
            if stop.is_set():
                raise InterruptedError()
            part = json.loads(line)
            if "error" in part:
                raise RuntimeError(part["error"])
            emit(part["message"]["content"])
            if part.get("done"):
                if part.get("done_reason") == "length":
                    raise RuntimeError("Output truncated. Try a smaller edit.")
                return part.get("prompt_eval_count", 0), part.get("eval_count", 0)
    raise RuntimeError("Incomplete Ollama response")


def codex_exe():
    bundled = Path(__file__).resolve().parent/"tools"/"codex"/"codex.exe"
    if bundled.is_file():
        return str(bundled)
    npm = Path.home() / "AppData/Roaming/npm/node_modules/@openai/codex/node_modules/@openai"
    binary = shutil.which("codex.exe") or next(npm.glob("codex-win32-*/vendor/*/bin/codex.exe"), None)
    if not binary and os.name != "nt":
        binary = shutil.which("codex")
    if not binary:
        raise RuntimeError("Codex missing. Reinstall Chat-IDE using the Windows installer.")
    return str(binary)


class Codex:
    def __init__(self, stop=None):
        self.stop = stop or threading.Event()
        self.events = queue.Queue()
        self.seq = 0

    def __enter__(self):
        if self.stop.is_set():
            raise InterruptedError()
        env = codex_environment()
        binary = codex_exe()
        # Codex requires an explicitly configured home to exist on first use.
        try:
            Path(env["CODEX_HOME"]).mkdir(mode=0o700,exist_ok=True)
        except OSError as exc:
            raise RuntimeError("Cannot create the Codex folder in your Windows profile.") from exc
        self.tmp = tempfile.TemporaryDirectory()
        self.proc = subprocess.Popen([binary, "app-server", "-c", 'model_provider="openai"',
                                      "-c", 'web_search="disabled"'],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     creationflags=HIDDEN, cwd=self.tmp.name, env=env, encoding="utf-8")
        threading.Thread(target=self.read, daemon=True).start()
        try:
            self.call("initialize", {"clientInfo": {"name": "chat_ide", "version": APP_VERSION}})
            self.send({"method": "initialized"})
            return self
        except Exception:
            self.__exit__()
            raise

    def __exit__(self, *args):
        self.proc.stdin.close()
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        self.proc.stdout.close()
        self.tmp.cleanup()

    def read(self):
        try:
            for line in self.proc.stdout:
                self.events.put(json.loads(line))
        finally:
            self.events.put(None)

    def send(self, msg):
        payload=json.dumps(msg)+"\n"
        if self.stop.is_set():
            raise InterruptedError()
        self.proc.stdin.write(payload)
        self.proc.stdin.flush()

    def event(self, deadline):
        while time.monotonic() < deadline:
            if self.stop.is_set():
                raise InterruptedError()
            try:
                msg = self.events.get(timeout=.15)
            except queue.Empty:
                continue
            if msg is None:
                raise RuntimeError("Codex stopped. Check codex login.")
            if "method" in msg and "id" in msg:
                self.send(dict(id=msg["id"], error=dict(code=-32601, message="Tools disabled")))
                continue
            return msg
        raise TimeoutError("Codex timed out")

    def call(self, method, params):
        self.seq += 1
        self.send(dict(id=self.seq, method=method, params=params))
        deadline = time.monotonic() + 25
        while True:
            msg = self.event(deadline)
            if msg.get("id") == self.seq:
                if "error" in msg:
                    raise RuntimeError(msg["error"]["message"])
                return msg["result"]

    def sign_in(self,open_browser):
        account = self.call("account/read", {"refreshToken":False}).get("account")
        if account:
            if account.get("type")=="chatgpt":
                return
            raise RuntimeError("Codex is using another login type. Sign out of that profile before connecting ChatGPT.")
        login = self.call("account/login/start",{"type":"chatgpt"})
        url = login["authUrl"]
        parts = urlsplit(url)
        if (parts.scheme!="https" or parts.netloc not in {"auth.openai.com","chatgpt.com","auth.chatgpt.com"}
                or not open_browser(url)):
            self.call("account/login/cancel",{"loginId":login["loginId"]})
            raise RuntimeError("Could not open the official sign-in page. Check your default browser.")
        deadline = time.monotonic()+300
        while True:
            msg = self.event(deadline)
            p = msg.get("params",{})
            if msg.get("method")=="account/login/completed" and p.get("loginId")==login["loginId"]:
                if not p.get("success"):
                    raise RuntimeError("Sign-in was not completed. Try again.")
                return

    def limits(self):
        account = self.call("account/read", {"refreshToken": False}).get("account") or {}
        if account.get("type") != "chatgpt":
            raise RuntimeError("Session expired. Sign in with ChatGPT again.")
        data = self.call("account/rateLimits/read", {})
        return (data.get("rateLimitsByLimitId") or {}).get("codex") or data["rateLimits"]

    def catalog(self):
        return [m["model"] for m in self.call("model/list", {})["data"] if not m.get("hidden")]


def codex_environment():
    # Resolve auth at runtime under the current OS profile. Never use a
    # publisher-supplied key or an inherited shared Codex directory.
    env = {k:v for k,v in os.environ.items()
           if not k.upper().startswith(("OPENAI_", "CODEX_", "CHATGPT_", "GH_", "GITHUB_"))}
    env["CODEX_HOME"] = str(Path.home()/".codex")
    return env


def eligible(limits):
    windows = [limits.get(k) for k in ("primary", "secondary") if limits.get(k)]
    credits = limits.get("credits") or {}
    return bool(windows) and not limits.get("spendControlReached") and not limits.get("rateLimitReachedType") and credits.get("hasCredits") is False and not credits.get("unlimited") and all(
        w.get("usedPercent", 100) < 90 and (w.get("resetsAt") or 0) > time.time() for w in windows)


def chatgpt(name, prompt, emit, stop, session=None):
    if stop.is_set():
        raise InterruptedError()
    with (nullcontext(session) if session is not None else Codex(stop)) as client:
        if not eligible(client.limits()) or name not in client.catalog():
            raise RuntimeError("Subscription quota or model unavailable. Use local inference.")
        result = client.call("thread/start", dict(model=name, modelProvider="openai",
            ephemeral=True, sandbox="read-only", approvalPolicy="never",
            developerInstructions="Reply in text only. Never invoke tools or read files."))
        if stop.is_set():
            raise InterruptedError()
        client.call("turn/start", {"threadId": result["thread"]["id"], "input": [{"type":"text","text":prompt}]})
        deadline = time.monotonic() + 240
        tokens = (0, 0)
        while True:
            msg = client.event(deadline)
            method, p = msg.get("method"), msg.get("params", {})
            if p.get("threadId",result["thread"]["id"]) != result["thread"]["id"]:
                continue
            if method == "item/agentMessage/delta":
                emit(p["delta"])
            if method == "thread/tokenUsage/updated":
                usage = p["tokenUsage"]["total"]
                tokens = (usage["inputTokens"], usage["outputTokens"])
            if method == "turn/completed":
                turn = p["turn"]
                if turn["status"] != "completed":
                    raise RuntimeError((turn.get("error") or {}).get("message", "Turn interrupted"))
                return tokens


def route(choice, strategy, task, local_names, cloud_names):
    if choice != "Auto":
        if choice in local_names:
            return "Local", choice
        if choice in cloud_names:
            return "ChatGPT", choice
        raise ValueError("Selected model unavailable")
    complex_task = len(task) > 350 or any(k in task.lower() for k in ("debug", "refactor", "architecture", "review"))
    if cloud_names and (not local_names or strategy == "Quality" or (strategy == "Balanced" and complex_task)):
        return "ChatGPT", cloud_names[0]
    if local_names:
        return "Local", local_names[0]
    raise ValueError("No eligible model. Check AI usage and refresh connections.")

