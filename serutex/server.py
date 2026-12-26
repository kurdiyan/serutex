"""The browser editor: a small web server that only this computer can reach."""
from __future__ import annotations

import json
import re
import secrets
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import build as builder, project as pj, review, texsource as tex
from .project import KitError

WEB = Path(__file__).parent / "web"
TEXT = {".tex", ".bib", ".cls", ".sty", ".bst", ".txt", ".md", ".py", ".json", ".csv", ".yml", ".yaml", ".r", ".tikz", ".cfg"}
VIEW = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
        ".pdf": "application/pdf"}
# Spelled out because Windows can hold wrong types for these in its registry
STATIC = {".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
MAX_BODY = 500 * 1024**2
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "worker-src 'self' blob:; font-src 'self' data: blob:; frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'none'")


class App:
    def __init__(self, extra: Path | None = None):
        self.token = secrets.token_urlsafe(24)
        self.extra = {extra.name: extra} if extra and extra.parent != pj.PROJECTS.resolve() else {}
        self.locks: dict[str, threading.Lock] = {}

    def projects(self) -> list[str]:
        here = {p.parent.name for p in pj.PROJECTS.glob(f"*/{pj.CONFIG}")}
        return sorted(here | set(self.extra))

    def root(self, name: str) -> Path:
        if name in self.extra:
            return self.extra[name]
        if name not in self.projects():
            raise KitError(f"No project called {name!r}.")
        return (pj.PROJECTS / name).resolve()

    def lock(self, name: str) -> threading.Lock:
        return self.locks.setdefault(name, threading.Lock())


def inside(root: Path, rel: str) -> Path:
    """A path inside the project. Anything that points elsewhere, or into hidden folders, is refused."""
    path = (root / rel).resolve()
    parts = path.relative_to(root).parts if root in path.parents else ()
    if not parts or ".git" in parts or ".snapshots" in parts:
        raise KitError("That file is outside the project.")
    return path


# ---------------------------------------------------------------- actions
def list_files(root: Path) -> list[dict]:
    out = []
    for p in pj.project_files(root):
        rel = p.relative_to(root)
        if any(part.startswith(".") for part in rel.parts):
            continue
        kind = "text" if p.suffix.lower() in TEXT else "view" if p.suffix.lower() in VIEW else "other"
        out.append({"path": rel.as_posix(), "kind": kind})
    return out


def symbols(root: Path) -> dict:
    cfg = pj.load_config(root)
    texts = {p: tex.strip_comments(tex.read(p)) for p in tex.source_files(root, cfg["main"])}
    labels = sorted({m for t in texts.values() for m in tex.LABEL.findall(t) if "#" not in m})
    cites = []
    for bib in pj.bib_files(root, texts):
        if not bib.is_file():
            continue
        text = tex.read(bib)
        starts = [m for m in tex.BIBKEY.finditer(text)]
        for m, nxt in zip(starts, [s.start() for s in starts[1:]] + [len(text)]):
            entry = text[m.start():nxt]

            def field(name):
                f = re.search(r"\b%s\s*=\s*[{\"](.*?)[}\"]\s*,?\s*$" % name, entry, re.M | re.I)
                return re.sub(r"[{}\\]", "", f.group(1)) if f else ""
            cites.append({"key": m.group(1), "title": field("title")[:120],
                          "who": (field("author").split(" and ")[0] + " " + field("year")).strip()})
    return {"labels": labels, "cites": cites}


def get_api(app: App, parts: list[str], q: dict):
    if parts == ["home"]:
        return {"projects": app.projects(), "templates": pj.templates(), "ready": bool(builder.find_tool("pdflatex"))}
    if len(parts) == 3 and parts[0] == "p":
        root, what = app.root(parts[1]), parts[2]
        if what == "files":
            cfg = pj.load_config(root)
            pdf = root / "build" / (Path(cfg["main"]).stem + ".pdf")
            return {"files": list_files(root), "main": cfg["main"], "pdf": pdf.stat().st_mtime_ns if pdf.is_file() else 0,
                    "folder": str(root), "sync": review.has_remote(root), "tools": review.tools()}
        if what == "file":
            path = inside(root, q["path"])
            if not path.is_file():
                raise KitError(f"{q['path']} is no longer there.")
            return {"text": tex.read(path), "stamp": str(path.stat().st_mtime_ns)}
        if what == "symbols":
            return symbols(root)
        if what == "words":
            cfg = pj.load_config(root)
            return {**tex.word_report(root, cfg["main"]), "limit": cfg["word_limit"], "note": cfg.get("count_note", "")}
        if what == "check":
            return {"issues": pj.check(root)}
        if what == "comments":
            return {"comments": review.comments(root)}
        if what == "search":
            return {"found": review.search(root, q.get("q", ""))}
        if what == "compare":
            return review.compare(root, q["name"])
        if what == "snapshots":
            return {"snapshots": pj.snapshots(root)}
    return None


def post_api(app: App, parts: list[str], q: dict, body: bytes):
    if parts == ["import"]:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "upload.zip"
            source.write_bytes(body)
            return {"name": pj.import_zip(source, pj.PROJECTS / pj.safe_name(q["name"])).name}
    if len(parts) == 3 and parts[0] == "p" and parts[2] == "upload":
        root = app.root(parts[1])
        path = inside(root, q["path"])
        if path.exists() and q.get("replace") != "1":
            return {"exists": True}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        return {"ok": True}

    data = json.loads(body or b"{}")
    if parts == ["new"]:
        root = pj.new_project(pj.PROJECTS / pj.safe_name(data["name"]), data["template"], data.get("details"))
        return {"name": root.name}
    if len(parts) != 3 or parts[0] != "p":
        return None
    name, what = parts[1], parts[2]
    root = app.root(name)
    if what == "save":
        path = inside(root, data["path"])
        with app.lock(name + "/save"):
            if path.is_file() and data.get("stamp") and str(path.stat().st_mtime_ns) != data["stamp"] and not data.get("force"):
                if tex.read(path).replace("\r\n", "\n") != data["text"]:
                    return {"conflict": True}
            tmp = path.with_name(path.name + ".saving")
            tmp.write_text(data["text"], "utf-8", newline="\n")
            tmp.replace(path)
            return {"stamp": str(path.stat().st_mtime_ns)}
    if what == "build":
        with app.lock(name):
            pj.auto_snapshot(root)
            return builder.build(root, only=data.get("only"))
    if what == "changes-pdf":
        with app.lock(name):
            return review.changes_pdf(root, data["name"])
    if what == "word":
        return {"file": "build/" + review.word_copy(root).name}
    if what == "zip":
        (root / "build").mkdir(exist_ok=True)
        return {"file": "build/" + pj.write_zip(root, root / "build" / (root.name + "-source.zip")).name}
    if what == "doi":
        return review.add_doi(root, data["doi"])
    if what == "sync":
        with app.lock(name):
            return review.sync(root)
    if what == "create":
        path = inside(root, data["path"])
        if path.exists():
            raise KitError(f"{data['path']} already exists.")
        if path.suffix.lower() not in TEXT:
            raise KitError("Give the file a text ending such as .tex or .bib.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", "utf-8")
        return {"ok": True}
    if what == "rename":
        old, new = inside(root, data["path"]), inside(root, data["to"])
        if new.exists():
            raise KitError(f"{data['to']} already exists.")
        new.parent.mkdir(parents=True, exist_ok=True)
        old.rename(new)
        return {"ok": True}
    if what == "delete":  # recoverable: a snapshot is taken first
        path = inside(root, data["path"])
        if path == root / pj.load_config(root)["main"]:
            raise KitError("The main file cannot be deleted.")
        pj.snapshot(root, "before deleting " + path.name)
        path.unlink()
        return {"ok": True}
    if what == "snapshot":
        return {"name": pj.snapshot(root, data.get("label", ""))}
    if what == "restore":
        return {"before": pj.restore(root, data["name"])}
    if what == "to-pdf":
        return {"at": builder.synctex_forward(root, data["path"], int(data["line"]))}
    if what == "to-source":
        return {"at": builder.synctex_back(root, int(data["page"]), float(data["x"]), float(data["y"]))}
    return None


# ---------------------------------------------------------------- HTTP
def make_handler(app: App, port: int):
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send(self, status: int, body: bytes, kind: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json(self, value, status=200):
            self.send(status, json.dumps(value).encode(), "application/json")

        def handle_request(self, post: bool):
            # Host check stops other websites reaching this server through a renamed address;
            # the token stops them sending it commands.
            if self.headers.get("Host") not in hosts:
                return self.send(403, b"Forbidden", "text/plain")
            url = urlparse(self.path)
            parts = [unquote(p) for p in url.path.strip("/").split("/") if p]
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if post:
                    size = int(self.headers.get("Content-Length") or 0)
                    if self.headers.get("X-Thesis-Token") != app.token or size > MAX_BODY:
                        self.close_connection = True
                        return self.send(403, b"Forbidden", "text/plain")
                    body = self.rfile.read(size)
                    result = post_api(app, parts[1:], q, body) if parts[:1] == ["api"] else None
                    return self.json(result) if result is not None else self.json({"error": "Unknown request"}, 404)
                if not parts or parts[0] == "edit":
                    page = (WEB / "index.html").read_text("utf-8").replace("@TOKEN@", app.token)
                    return self.send(200, page.encode(), "text/html; charset=utf-8")
                if parts[0] == "static":
                    path = (WEB / "/".join(parts[1:])).resolve()
                    if WEB.resolve() not in path.parents or not path.is_file():
                        return self.send(404, b"Not found", "text/plain")
                    return self.send(200, path.read_bytes(), STATIC.get(path.suffix, "text/plain; charset=utf-8"))
                if parts[0] == "raw" and len(parts) > 2:
                    root = app.root(parts[1])
                    path = inside(root, "/".join(parts[2:]))
                    if not path.is_file():
                        return self.send(404, b"Not found", "text/plain")
                    kind = VIEW.get(path.suffix.lower())
                    extra = {} if kind else {"Content-Disposition": "attachment"}
                    return self.send(200, path.read_bytes(), kind or "application/octet-stream", extra)
                if parts[0] == "api":
                    result = get_api(app, parts[1:], q)
                    return self.json(result) if result is not None else self.json({"error": "Unknown request"}, 404)
                return self.send(404, b"Not found", "text/plain")
            except KitError as err:
                return self.json({"error": str(err)}, 400)
            except (KeyError, ValueError) as err:
                return self.json({"error": f"Bad request: {err}"}, 400)
            except OSError as err:
                return self.json({"error": str(err)}, 500)

        def do_GET(self):
            self.handle_request(post=False)

        def do_POST(self):
            self.handle_request(post=True)

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def start(project: Path | None, port: int) -> tuple[Server, str]:
    pj.PROJECTS.mkdir(exist_ok=True)
    if project:
        pj.adopt(project)
    app = App(project)
    for attempt in range(port, port + 20):
        try:
            server = Server(("127.0.0.1", attempt), BaseHTTPRequestHandler)
        except OSError:
            continue
        server.RequestHandlerClass = make_handler(app, attempt)
        return server, f"http://127.0.0.1:{attempt}/" + (f"edit/{project.name}" if project else "")
    raise KitError(f"Ports {port} to {port + 19} are all in use. Try --port 9000.")


def serve(project: Path | None, port: int = 8765, browser: bool = True) -> None:
    server, url = start(project, port)
    print(f"SeruTeX is running at {url}\nKeep this window open while you write. Press Ctrl+C to stop.")
    if browser:
        threading.Timer(0.4, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    finally:
        server.server_close()
