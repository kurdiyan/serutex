"""Comments, comparing versions, references by DOI, Word copies, search and Git sync."""
from __future__ import annotations

import difflib
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from . import build as builder, project as pj, texsource as tex
from .project import KitError

# A comment is an ordinary LaTeX comment line, so it travels with the file to VS Code, Git and Overleaf:
#   % [COMMENT Ani 2026-12-26] Is this the right reference?
COMMENT = re.compile(r"^\s*%\s*\[COMMENT\s+(.*?)\s+(\d{4}-\d{2}-\d{2})\]\s*(.*)$")
WORDS = re.compile(r"\s+|\\[A-Za-z@]+|\w+|[^\w\s]")


def comments(root: Path) -> list[dict]:
    out = []
    for path in pj.project_files(root):
        if path.suffix == ".tex":
            for n, line in enumerate(tex.read(path).splitlines(), 1):
                if m := COMMENT.match(line):
                    out.append({"file": path.relative_to(root).as_posix(), "line": n, "who": m.group(1),
                                "when": m.group(2), "text": m.group(3)})
    return out


def search(root: Path, words: str, limit: int = 200) -> list[dict]:
    words, out = words.strip().lower(), []
    if len(words) < 2:
        return out
    for path in pj.project_files(root):
        if path.suffix in (".tex", ".bib"):
            for n, line in enumerate(tex.read(path).splitlines(), 1):
                at = line.lower().find(words)
                if at >= 0:
                    out.append({"file": path.relative_to(root).as_posix(), "line": n, "text": line[max(0, at - 50):at + 110].strip()})
                    if len(out) >= limit:
                        return out
    return out


# ---------------------------------------------------------------- comparing versions
def _snapshot_texts(root: Path, name: str) -> dict[str, str]:
    source = root / ".snapshots" / Path(name).name
    if not source.is_file():
        raise KitError(f"No saved version called {name}.")
    with zipfile.ZipFile(source) as zf:
        return {m.filename: zf.read(m).decode("utf-8", "replace").replace("\r\n", "\n")
                for m in zf.infolist() if m.filename.endswith((".tex", ".bib"))}


def _word_diff(old: str, new: str) -> list[list[str]]:
    a, b = WORDS.findall(old), WORDS.findall(new)
    parts = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            parts.append(["same", "".join(a[i1:i2])])
        else:
            if i2 > i1:
                parts.append(["del", "".join(a[i1:i2])])
            if j2 > j1:
                parts.append(["add", "".join(b[j1:j2])])
    return parts


def compare(root: Path, name: str) -> dict:
    """What changed since a saved version, word by word."""
    old = _snapshot_texts(root, name)
    new = {p.relative_to(root).as_posix(): tex.read(p).replace("\r\n", "\n")
           for p in pj.project_files(root) if p.suffix in (".tex", ".bib")}
    changes, added, removed = [], 0, 0
    for file in sorted(set(old) | set(new)):
        a, b = old.get(file, "").split("\n"), new.get(file, "").split("\n")
        if a == b:
            continue
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            before, after = "\n".join(a[i1:i2]), "\n".join(b[j1:j2])
            if len(before) + len(after) > 20000:  # whole chapters: no need for word detail
                parts = [["del", before]] * bool(before) + [["add", after]] * bool(after)
            else:
                parts = _word_diff(before, after)
            added += sum(len(re.findall(r"\w+", t)) for k, t in parts if k == "add")
            removed += sum(len(re.findall(r"\w+", t)) for k, t in parts if k == "del")
            changes.append({"file": file, "line": j1 + 1, "exists": file in new, "parts": parts})
    return {"changes": changes, "added": added, "removed": removed, "pdf": bool(builder.find_tool("latexdiff"))}


def changes_pdf(root: Path, name: str) -> dict:
    """A PDF with additions and deletions marked, for a supervisor or examiner."""
    exe = builder.find_tool("latexdiff")
    if not exe:
        raise KitError("latexdiff was not found. It comes with TeX Live; MiKTeX also needs Perl.")
    cfg, texts = pj.load_config(root), _snapshot_texts(root, name)
    if cfg["main"] not in texts:
        raise KitError("That version has no main file to compare with.")
    with tempfile.TemporaryDirectory() as tmp:
        for rel, text in texts.items():
            path = (Path(tmp) / rel).resolve()
            if Path(tmp).resolve() not in path.parents:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, "utf-8")
        done = subprocess.run([exe, "--flatten", "--encoding=utf8", str(Path(tmp) / cfg["main"]), str(root / cfg["main"])],
                              cwd=root, env=builder.tex_env(root), capture_output=True, timeout=300)
    if b"\\begin{document}" not in done.stdout:
        raise KitError("latexdiff could not compare these versions: " + done.stderr.decode("utf-8", "replace")[-300:])
    (root / "build").mkdir(exist_ok=True)
    (root / "build" / "changes.tex").write_bytes(done.stdout)
    return builder.build(root, main="build/changes.tex")


# ---------------------------------------------------------------- references by DOI
def fetch_bibtex(doi: str) -> str:
    request = urllib.request.Request("https://doi.org/" + urllib.request.quote(doi, safe="/:;()._-<>"),
                                     headers={"Accept": "application/x-bibtex", "User-Agent": "SeruTeX/1.1"})
    try:
        with urllib.request.urlopen(request, timeout=20) as reply:
            return reply.read(200_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as err:
        raise KitError(f"doi.org does not know {doi}." if err.code == 404 else f"doi.org answered with error {err.code}. Try again later.")
    except OSError as err:
        raise KitError(f"Could not reach doi.org ({getattr(err, 'reason', err)}). Adding by DOI needs the internet.")


def add_doi(root: Path, text: str, fetch=fetch_bibtex) -> dict:
    found = re.search(r"10\.\d{4,9}/[^\s\"{},]+", text)
    if not found:
        raise KitError("That does not look like a DOI. One looks like 10.1002/qj.3803")
    doi = found.group(0).rstrip(".;")
    texts = {p: tex.strip_comments(tex.read(p)) for p in tex.source_files(root, pj.load_config(root)["main"])}
    bibs = pj.bib_files(root, texts)
    if not bibs:
        raise KitError("This thesis has no .bib file yet, so there is nowhere to add it.")
    keys: set[str] = set()
    for bib in (b for b in bibs if b.is_file()):
        content = tex.read(bib)
        keys |= set(tex.BIBKEY.findall(content))
        at = content.lower().find(doi.lower())
        if at >= 0 and (known := tex.BIBKEY.findall(content[:at])):
            return {"key": known[-1], "new": False}
    entry = fetch(doi).strip()
    head = re.match(r"@(\w+)\s*\{\s*([^,\s]*)\s*,", entry)
    if not head:
        raise KitError("doi.org sent back something that is not a reference.")

    def field(name):
        m = re.search(r"\b%s\s*=\s*[{\"]?([^}\",]+)" % name, entry, re.I)
        return m.group(1) if m else ""
    first = re.split(r"\s+and\s+", field("author") or head.group(2))[0].split()
    base = re.sub(r"[^a-z]", "", (first[-1] if first else "ref").lower()) + (re.search(r"\d{4}", field("year")) or [""])[0]
    key = base or "ref"
    for suffix in "bcdefghijklmnopqrstuvwxyz":
        if key not in keys:
            break
        key = base + suffix
    entry = f"@{head.group(1)}{{{key}," + entry[head.end():]
    entry = re.sub(r",\s+(?=[A-Za-z_-]+\s*=\s*[{\"\d a-z])", ",\n  ", entry)
    old = tex.read(bibs[0]) if bibs[0].is_file() else ""
    bibs[0].write_text(old.rstrip() + ("\n\n" if old.strip() else "") + entry + "\n", "utf-8", newline="\n")
    return {"key": key, "new": True}


# ---------------------------------------------------------------- Word copy
KINDS = {"en": {"figure": "Figure", "table": "Table", "equation": "Equation", "chapter": "Chapter", "section": "Section",
                "subsection": "Section", "subsubsection": "Section", "appendix": "Appendix"},
         "id": {"figure": "Gambar", "table": "Tabel", "equation": "Persamaan", "chapter": "Bab", "section": "Subbab",
                "subsection": "Subbab", "subsubsection": "Subbab", "appendix": "Lampiran"}}


def _flat(root: Path, name: str, seen: tuple = ()) -> str:
    path = tex.resolve_tex(root, name)
    if not path or path in seen:
        return ""
    return tex.INCLUDE.sub(lambda m: "\n" + _flat(root, m.group(1), seen + (path,)) + "\n", tex.strip_comments(tex.read(path)))


def _for_word(root: Path, main: str) -> str:
    """The whole thesis as one plain LaTeX text, with the real numbers of figures, chapters and equations filled in."""
    source = _flat(root, main)
    aux = "".join(p.read_text("utf-8", "replace") for p in (root / "build").rglob("*.aux")) if (root / "build").is_dir() else ""
    numbers = dict(re.findall(r"\\newlabel\{([^}@]+)\}\{\{([^{}]*)\}", aux))
    kinds = dict(re.findall(r"\\newlabel\{([^}@]+)@cref\}\{\{\[([a-z]+)\]", aux))
    names = KINDS["id" if re.search(r"\\documentclass\[[^\]]*\bid\b", source) else "en"]
    joint = " dan " if names is KINDS["id"] else " and "

    def refer(m):
        keys = [k.strip() for k in m.group(2).split(",")]
        if any(k not in numbers for k in keys):
            return m.group(0)
        if m.group(1) in ("ref", "pageref"):
            return numbers[keys[0]] if m.group(1) == "ref" else m.group(0)
        if m.group(1) == "eqref":
            return f"({numbers[keys[0]]})"
        texts = [f"{names.get(kinds.get(k, ''), '')} {numbers[k]}".strip() for k in keys]
        return texts[0] if len(texts) == 1 else ", ".join(texts[:-1]) + joint + texts[-1]
    source = re.sub(r"\\(ref|eqref|[cC]ref)\*?\{([^}]+)\}", refer, source)
    source = re.sub(r"\\begin\{frontpage\}\{([^{}]*)\}", r"\\chapter*{\1}", source).replace("\\end{frontpage}", "")
    return source


def word_copy(root: Path) -> Path:
    exe = builder.find_tool("pandoc")
    if not exe:
        raise KitError("Word copies need Pandoc (free): https://pandoc.org/installing.html")
    cfg = pj.load_config(root)
    texts = {p: tex.strip_comments(tex.read(p)) for p in tex.source_files(root, cfg["main"])}
    out = root / "build" / (root.name + ".docx")
    out.parent.mkdir(exist_ok=True)
    args = [exe, "-", "--from=latex", "--citeproc", "--number-sections", "--toc", "-o", str(out),
            "--resource-path=" + os.pathsep.join([".", "figures", "build"])]
    args += [f"--bibliography={b}" for b in pj.bib_files(root, texts) if b.is_file()]
    done = subprocess.run(args, cwd=root, env=builder.tex_env(root), input=_for_word(root, cfg["main"]).encode("utf-8"),
                          capture_output=True, timeout=300)
    if done.returncode:
        raise KitError("Pandoc could not read this thesis: " + done.stderr.decode("utf-8", "replace")[:400])
    return out


# ---------------------------------------------------------------- Git
def _git(root: Path, *args) -> subprocess.CompletedProcess:
    env = {**builder.tex_env(), "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run([builder.find_tool("git"), *args], cwd=root, env=env, capture_output=True, timeout=180)


def has_remote(root: Path) -> bool:
    # The thesis needs its own .git: without it, Git would use the shared SeruTeX repo around it.
    return bool((root / ".git").exists() and builder.find_tool("git") and _git(root, "remote").stdout.strip())


def sync(root: Path) -> dict:
    """Commit, fetch the other person's work, combine, send. Stops without changing files if both edited the same lines."""
    if not has_remote(root):
        raise KitError("This thesis is not linked to a GitHub repo yet. See the README, under Backups.")

    def must(what, *args):
        done = _git(root, *args)
        if done.returncode:
            raise KitError(f"{what}: " + (done.stderr or done.stdout).decode("utf-8", "replace").strip()[-400:])
        return done.stdout.decode("utf-8", "replace")
    if must("Git", "status", "--porcelain").strip():
        must("Git could not save", "add", "-A")
        must("Git could not save", "commit", "-m", "Thesis " + time.strftime("%Y-%m-%d %H:%M"))
    branch = must("Git", "rev-parse", "--abbrev-ref", "HEAD").strip()
    must("Could not reach GitHub", "fetch", "origin")
    got = 0
    if not _git(root, "rev-parse", "--verify", f"origin/{branch}").returncode:
        got = int(must("Git", "rev-list", "--count", f"HEAD..origin/{branch}").strip() or 0)
        if got:
            pj.snapshot(root, "before sync", text_only=True)
            if _git(root, "merge", "--no-edit", f"origin/{branch}").returncode:
                files = _git(root, "diff", "--name-only", "--diff-filter=U").stdout.decode("utf-8", "replace").split()
                _git(root, "merge", "--abort")
                raise KitError("You both changed the same lines in " + (", ".join(files) or "a file") +
                               ". Nothing was overwritten. Open the folder in VS Code to choose between them.")
    must("Could not send to GitHub", "push", "-u", "origin", branch)
    return {"received": got}


def tools() -> dict:
    return {"word": bool(builder.find_tool("pandoc")), "changes": bool(builder.find_tool("latexdiff"))}
