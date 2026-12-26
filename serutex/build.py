"""Turning a project into a PDF. Runs LaTeX, the bibliography and the index as often as needed."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import texsource as tex
from .project import KitError, load_config

EXTRA_DIRS = ["/Library/TeX/texbin", "/usr/texbin", "/opt/homebrew/bin", "/usr/local/bin"]
if os.name == "nt":
    local = os.environ.get("LOCALAPPDATA", "")
    EXTRA_DIRS = [os.path.join(local, r"Programs\MiKTeX\miktex\bin\x64"), r"C:\Program Files\MiKTeX\miktex\bin\x64"]
    EXTRA_DIRS += [str(p) for p in sorted(Path(r"C:\texlive").glob("20*/bin/windows"), reverse=True)]


def tex_env(root: Path | None = None) -> dict:
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([env.get("PATH", "")] + EXTRA_DIRS)
    env["max_print_line"] = "2000"  # keeps log messages on one line
    if root:
        for var in ("BIBINPUTS", "BSTINPUTS", "TEXINPUTS"):
            env[var] = os.pathsep.join([".", str(root), env.get(var, "")])
    return env


def find_tool(name: str) -> str | None:
    return shutil.which(name, path=tex_env()["PATH"])


def _digest(build: Path, stem: str, exts) -> str:
    h = hashlib.sha256()
    for ext in exts:
        p = build / (stem + ext)
        h.update(p.read_bytes() if p.is_file() else b"-")
    for p in sorted(build.rglob("*.aux")):
        h.update(p.read_bytes())
    return h.hexdigest()


def include_name(root: Path, main: str, chapter: str) -> str | None:
    """How the main file names a chapter in \\include, or None if it is not brought in that way."""
    for m in re.finditer(r"\\include\s*\{([^}]+)\}", tex.strip_comments(tex.read(root / main))):
        if tex.resolve_tex(root, m.group(1)) == root / chapter:
            return m.group(1).strip()
    return None


def build(root: Path, on_step=lambda s: None, timeout: int = 1800, main: str | None = None, only: str | None = None) -> dict:
    """Returns {ok, pdf, seconds, issues, steps}. ok means a PDF was made with no errors.

    only: build one chapter, keeping the numbering and references of the last full build.
    main: build another file instead of the main one."""
    root = root.resolve()
    cfg = load_config(root)
    if main:
        cfg["main"] = main
    name = include_name(root, cfg["main"], only) if only else None
    if name and not (root / "build" / (Path(cfg["main"]).stem + ".aux")).is_file():
        name = None  # the first build has to be the whole thesis
    main_path = root / cfg["main"]
    if not main_path.is_file():
        raise KitError(f"The main file {cfg['main']} is missing.")
    engine = find_tool(cfg["engine"])
    if not engine:
        raise KitError(f"{cfg['engine']} was not found. Install LaTeX first: see docs/INSTALL.md")
    out = root / "build"
    out.mkdir(exist_ok=True)
    for p in tex.source_files(root, cfg["main"]):  # \include needs matching folders
        if root in p.resolve().parents:
            (out / p.relative_to(root).parent).mkdir(parents=True, exist_ok=True)
    stem, env, began, steps = main_path.stem, tex_env(root), time.time(), []
    pdf, log = out / (stem + ".pdf"), out / (stem + ".log")
    old_pdf = pdf.stat().st_mtime_ns if pdf.is_file() else 0

    def run(label, args, cwd=root):
        on_step(label)
        steps.append(label)
        left = timeout - (time.time() - began)
        try:
            return subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, timeout=max(left, 1)).stdout.decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            raise KitError(f"Stopped after {timeout} seconds while running {label}.")

    latex = [engine, "-interaction=nonstopmode", "-file-line-error", "-synctex=1",
             "-output-directory=build", "-jobname=" + stem,
             "\\includeonly{%s}\\input{%s}" % (name, cfg["main"]) if name else cfg["main"]]
    state_exts = (".toc", ".lof", ".lot", ".out", ".bbl", ".ind", ".gls")
    issues: list[dict] = []
    state = _digest(out, stem, state_exts)
    run(cfg["engine"], latex)

    # bibliography
    bcf, aux = out / (stem + ".bcf"), out / (stem + ".aux")
    aux_text = "".join(p.read_text("utf-8", "replace") for p in out.rglob("*.aux")) if aux.is_file() else ""
    uses_biber = bcf.is_file() and "biblatex" in (log.read_text("utf-8", "replace") if log.is_file() else "")
    bib_in = hashlib.sha256()
    for p in sorted(root.glob("*.bib")) + sorted(root.glob("*/*.bib")):
        bib_in.update(p.read_bytes())
    if uses_biber:
        bib_in.update(bcf.read_bytes())
    else:
        bib_in.update("".join(sorted(re.findall(r"\\(?:citation|bibdata|bibstyle)\{.*?\}", aux_text))).encode())
    stamp = out / ".bib-stamp"
    stopped = log.is_file() and "no output PDF file produced" in log.read_text("utf-8", "replace")
    log_text = log.read_text("utf-8", "replace") if log.is_file() else ""
    if name and not re.search(r"Citation .* undefined", log_text):
        stopped = True  # one chapter, nothing new cited: a single run is enough
    if not stopped and (uses_biber or "\\bibdata" in aux_text) and not (
            (out / (stem + ".bbl")).is_file() and stamp.is_file() and stamp.read_text() == bib_in.hexdigest()):
        tool = "biber" if uses_biber else "bibtex"
        exe = find_tool(tool)
        if not exe:
            issues.append(_issue("error", f"{tool} was not found, so the references are missing. See docs/INSTALL.md"))
        else:
            text = (run("biber", [exe, "--input-directory", "build", "--output-directory", "build", stem]) if uses_biber
                    else run("bibtex", [exe, stem], cwd=out))
            found = _parse_bib(text)
            issues += found
            if not any(i["level"] == "error" for i in found):
                stamp.write_text(bib_in.hexdigest())
    if (out / (stem + ".idx")).is_file() and find_tool("makeindex"):
        run("makeindex", [find_tool("makeindex"), "-q", stem + ".idx"], cwd=out)
    if (out / (stem + ".glo")).is_file():
        exe = find_tool("makeglossaries") or find_tool("makeglossaries-lite")
        if exe:
            run("makeglossaries", [exe, stem], cwd=out)

    for _ in range(0 if stopped else 4):  # repeat until page numbers and references settle
        now = _digest(out, stem, state_exts)
        if now == state:
            break
        state = now
        run(cfg["engine"], latex)

    issues = parse_log(log, root) + issues
    made = pdf.is_file() and pdf.stat().st_mtime_ns != old_pdf
    if not made and not any(i["level"] == "error" for i in issues):
        issues.insert(0, _issue("error", "LaTeX stopped without making a PDF. Look in build/%s.log" % stem))
    errors = [i for i in issues if i["level"] == "error"]
    return {"ok": made and not errors, "made": made, "pdf": str(pdf) if pdf.is_file() else None,
            "seconds": round(time.time() - began, 1), "issues": issues, "steps": steps, "only": bool(name)}


def _issue(level, message, file="", line=0, hint=""):
    return {"level": level, "message": message, "file": file, "line": line, "hint": hint}


# What an error usually means: (pattern, key). The texts are in HINT_TEXT and, for the app, in web/i18n.js.
HINTS = [
    (r"Undefined control sequence", "command"),
    (r"Missing \$ inserted|Display math should end|Bad math environment", "maths"),
    (r"File `[^']+\.(sty|cls|bst|def|fd|tfm)' not found|not loadable", "package"),
    (r"File `[^']+' not found|Figure file|Cannot find image", "file"),
    (r"EPS figure", "eps"),
    (r"Missing [{}] inserted|Extra \}|Too many \}|Runaway argument|File ended while scanning|Paragraph ended before", "brace"),
    (r"Misplaced alignment tab|Extra alignment tab", "ampersand"),
    (r"Environment .* undefined", "environment"),
    (r"\\begin\{.*\} on input line .* ended by|\\end\{", "pair"),
    (r"Unicode character", "unicode"),
    (r"Something's wrong--perhaps a missing \\item", "item"),
    (r"There's no line here to end", "newline"),
    (r"Too many unprocessed floats", "floats"),
    (r"Not in outer par mode|Float\(s\) lost", "float"),
    (r"Command .* already defined", "defined"),
    (r"Option clash", "clash"),
    (r"Can be used only in preamble", "preamble"),
    (r"Illegal parameter number|You can't use `macro parameter", "hash"),
]
HINT_TEXT = {
    "command": "The command is misspelled, or its package is not loaded.",
    "maths": "Maths outside $...$, or an _ or ^ in ordinary text. Write \\_ for a plain underscore.",
    "package": "A LaTeX package is not installed. See docs/INSTALL.md.",
    "file": "The file name or folder does not match. Capital letters count.",
    "eps": "Save the figure as PDF instead, or install Ghostscript.",
    "brace": "A { or } does not match. Look on this line and just before it.",
    "ampersand": "Too many & for the columns of this table. For an ordinary & sign, write \\&.",
    "environment": "The \\begin{...} name is misspelled, or its package is not loaded.",
    "pair": "A \\begin{...} and its \\end{...} do not match.",
    "unicode": "This character cannot be printed as typed. It often comes from copying a PDF: retype it.",
    "item": "A list needs \\item before its text.",
    "newline": "\\\\ stands on an empty line. Remove it, or leave a blank line instead.",
    "floats": "Too many figures in a row. Put \\clearpage between some of them.",
    "float": "A figure or table sits inside another box. Move it out.",
    "defined": "This name is taken. Use \\renewcommand, or another name.",
    "clash": "The same package is loaded twice with different options.",
    "preamble": "Move this line above \\begin{document}.",
    "hash": "For an ordinary # sign, write \\#.",
}


def parse_log(log: Path, root: Path) -> list[dict]:
    if not log.is_file():
        return []
    text = log.read_text("utf-8", "replace")
    lines, issues, seen = text.splitlines(), [], set()

    def add(level, message, file="", line=0, hint=""):
        message = message.strip().rstrip(".")
        if (message, file, line) not in seen:
            seen.add((message, file, line))
            issues.append(_issue(level, message, file, line, hint))

    for i, line in enumerate(lines):
        m = re.match(r"^(?:\./)?([^:\n]*\.\w+):(\d+): (.*)$", line)
        if m:
            message = m.group(3)
            if "Undefined control sequence" in message and i + 1 < len(lines):
                name = re.search(r"(\\[A-Za-z@]+)\s*$", lines[i + 1])
                message += f" {name.group(1)}" if name else ""
            if "Fatal error occurred" in message or "Emergency stop" in message:
                continue
            gone = re.search(r"File `([^']+)' not found: using draft setting", message)
            if gone:
                message = f"Figure file {gone.group(1)} is missing"
                if gone.group(1).endswith("-eps-converted-to.pdf"):
                    message = f"EPS figure {gone.group(1)[:-21]}.eps could not be converted"
            clue = ""
            for pattern, hint in HINTS:
                if re.search(pattern, message):
                    clue = hint
                    break
            file = m.group(1).replace("\\", "/")
            if file.startswith("/"):
                try:
                    file = Path(file).resolve().relative_to(root).as_posix()
                except ValueError:
                    pass
            add("error", message, file, int(m.group(2)), clue)
        elif line.startswith("! ") and "==>" not in line:
            add("error", line[2:])
        elif re.search(r"Warning: (Citation|Reference) .* undefined", line):
            at = re.search(r"on input line (\d+)", line)
            what = re.search(r"(Citation|Reference) [`'\"]*([^'\"\s]+)", line)
            if what:
                add("warning", f"{what.group(1)} {what.group(2)} is undefined", "", int(at.group(1)) if at else 0)
        elif "multiply defined" in line and "Warning: Label" in line:
            add("warning", line.split("Warning:")[1])
        elif m2 := re.match(r"Overfull \\hbox \(([\d.]+)pt too wide\).*?lines? (\d+)", line):
            if float(m2.group(1)) > 15:
                add("info", f"Text sticks out {float(m2.group(1)) / 2.845:.0f} mm into the margin", "", int(m2.group(2)))
    return sorted(issues, key=lambda i: ("error", "warning", "info").index(i["level"]))


def _parse_bib(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        if m := re.match(r"(?:ERROR|WARN) - (.*)", line):
            level = "error" if line.startswith("ERROR") else "warning"
            if "didn't find a database entry" not in line:
                out.append(_issue(level, "Bibliography: " + m.group(1)))
        elif m := re.match(r"Warning--(.*)", line):
            if "didn't find a database entry" not in line and "empty " not in line:
                out.append(_issue("warning", "Bibliography: " + m.group(1)))
        elif re.match(r"(I was expecting|I couldn't open|.*---line \d+ of file)", line):
            out.append(_issue("error", "Bibliography: " + line))
    return out


# ---------------------------------------------------------------- jumping between source and PDF
def synctex_forward(root: Path, file: str, line: int) -> dict | None:
    exe, cfg = find_tool("synctex"), load_config(root)
    if not exe:
        return None
    pdf = f"build/{Path(cfg['main']).stem}.pdf"
    for spec in (f"{root.as_posix()}/./{file}", f"./{file}", file, f"{root.as_posix()}/{file}"):
        text = subprocess.run([exe, "view", "-i", f"{line}:1:{spec}", "-o", pdf], cwd=root, env=tex_env(),
                              capture_output=True, timeout=20).stdout.decode("utf-8", "replace")
        got = dict(re.findall(r"^(Page|x|y|h|v|W|H):([-\d.]+)", text, re.M)[:7])
        if "Page" in got:
            return {"page": int(got["Page"]), "y": float(got.get("v", 0)), "h": float(got.get("H", 0))}
    return None


def synctex_back(root: Path, page: int, x: float, y: float) -> dict | None:
    exe, cfg = find_tool("synctex"), load_config(root)
    if not exe:
        return None
    pdf = f"build/{Path(cfg['main']).stem}.pdf"
    text = subprocess.run([exe, "edit", "-o", f"{page}:{x}:{y}:{pdf}"], cwd=root, env=tex_env(),
                          capture_output=True, timeout=20).stdout.decode("utf-8", "replace")
    file, line = re.search(r"^Input:(.*)$", text, re.M), re.search(r"^Line:(\d+)", text, re.M)
    if not (file and line):
        return None
    path = Path(file.group(1).strip())
    path = path if path.is_absolute() else root / path
    try:
        return {"file": path.resolve().relative_to(root.resolve()).as_posix(), "line": int(line.group(1))}
    except ValueError:
        return None


def doctor() -> list[tuple[str, bool, str]]:
    """(name, found, comment) for each thing SeruTeX needs."""
    rows = [("Python", True, sys.version.split()[0])]
    for tool, why in (("pdflatex", "makes the PDF (required)"), ("biber", "references in the templates (required)"),
                      ("bibtex", "references in natbib projects"), ("synctex", "jump between text and PDF"),
                      ("latexdiff", "PDF with changes marked (optional)"), ("pandoc", "Word copies (optional)"),
                      ("latexmk", "VS Code build button (optional)"), ("git", "sync with GitHub (optional)"),
                      ("code", "VS Code from the command line (optional)")):
        rows.append((tool, bool(find_tool(tool)), why))
    kpse = find_tool("kpsewhich")
    if kpse:
        for sty in ("biblatex.sty", "newtxtext.sty", "XCharter.sty", "siunitx.sty", "titlesec.sty", "bahasai.ldf"):
            ok = subprocess.run([kpse, sty], capture_output=True, env=tex_env()).stdout.strip()
            rows.append((sty, bool(ok), "LaTeX package used by the templates"))
    return rows
