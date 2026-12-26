"""Creating, importing, checking and backing up thesis projects."""
from __future__ import annotations

import json
import re
import shutil
import time
import zipfile
from pathlib import Path, PurePosixPath

from . import texsource as tex

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = REPO / "templates"
PROJECTS = REPO / "projects"
CONFIG = "serutex.json"
SKIP_DIRS = {"build", ".snapshots", ".git", "__pycache__", "node_modules", "__MACOSX"}
MAX_IMPORT = 2 * 1024**3


class KitError(Exception):
    """A problem the user can fix; shown without a traceback."""


def templates() -> dict[str, dict]:
    order = ["uk", "uea", "us", "au", "id-skripsi", "id-tesis", "id-disertasi"]
    found = {p.parent.name: json.loads(p.read_text("utf-8")) for p in TEMPLATES.glob("*/template.json")}
    return dict(sorted(found.items(), key=lambda kv: (order.index(kv[0]) if kv[0] in order else 99, kv[0])))


def safe_name(name: str) -> str:
    name = re.sub(r"[^\w.-]+", "-", name.strip()).strip("-.")
    if not name:
        raise KitError("Give the project a name with at least one letter or number.")
    return name


def tex_escape(value: str) -> str:
    table = {"&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
             "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}"}
    return "".join(table.get(c, c) for c in " ".join(value.split()))


def load_config(root: Path) -> dict:
    cfg = {"main": "main.tex", "engine": "pdflatex", "word_limit": 0, "abstract_limit": 0}
    path = root / CONFIG
    if path.is_file():
        try:
            cfg.update(json.loads(path.read_text("utf-8")))
        except ValueError as err:
            raise KitError(f"{path} is not valid JSON: {err}")
    elif not (root / cfg["main"]).is_file():
        cfg["main"] = find_main(root)
    if cfg["engine"] not in ("pdflatex", "xelatex", "lualatex"):
        raise KitError(f"Unknown engine {cfg['engine']!r} in {CONFIG}. Use pdflatex, xelatex or lualatex.")
    return cfg


def find_main(root: Path) -> str:
    candidates = [p for p in sorted(root.glob("*.tex")) + sorted(root.glob("*/*.tex"))
                  if "\\documentclass" in tex.strip_comments(tex.read(p)) and "\\begin{document}" in tex.read(p)]
    if not candidates:
        raise KitError(f"No main .tex file (one with \\documentclass) found in {root}.")
    candidates.sort(key=lambda p: (len(p.relative_to(root).parts), p.name != "main.tex", p.name))
    return candidates[0].relative_to(root).as_posix()


def write_support_files(root: Path, main: str, ltex: str = "en-GB") -> None:
    """VS Code settings, git ignore list and the GitHub build. Never overwrites a file that is there."""
    shared = TEMPLATES / "_shared"
    for rel in (".vscode/settings.json", ".vscode/extensions.json", ".gitignore", ".latexmkrc",
                ".github/workflows/build-pdf.yml"):
        target = root / rel
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        text = (shared / rel).read_text("utf-8").replace("@LTEX@", ltex).replace("@MAIN@", main)
        target.write_text(text, "utf-8")


def new_project(target: Path, template: str, details: dict | None = None) -> Path:
    known = templates()
    if template not in known:
        raise KitError(f"No template called {template!r}. Choose from: {', '.join(known)}")
    if target.exists() and any(target.iterdir()):
        raise KitError(f"{target} already exists and is not empty.")
    meta = known[template]
    target.mkdir(parents=True, exist_ok=True)
    ignore = shutil.ignore_patterns("template.json", "__pycache__", ".github", ".vscode", ".gitignore", ".latexmkrc")
    for layer in ("_shared", meta.get("inherits"), template):
        if layer:
            shutil.copytree(TEMPLATES / layer, target, dirs_exist_ok=True, ignore=ignore)
    write_support_files(target, "main.tex", meta.get("ltex", "en-GB"))
    info = target / "info.tex"
    if details and info.is_file():
        text = info.read_text("utf-8")
        for command, value in details.items():
            if value:
                text = re.sub(r"(?m)^\\%s\{[^\n]*\}$" % re.escape(command),
                              lambda _: "\\%s{%s}" % (command, tex_escape(value)), text, count=1)
        info.write_text(text, "utf-8")
    cfg = {"main": "main.tex", "engine": "pdflatex", "template": template}
    cfg.update({k: meta[k] for k in ("word_limit", "abstract_limit", "count_note") if meta.get(k)})
    (target / CONFIG).write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return target


def import_zip(archive: Path, target: Path) -> Path:
    """Turn an Overleaf source download into a local project. Nothing in the thesis itself is changed."""
    if target.exists() and any(target.iterdir()):
        raise KitError(f"{target} already exists and is not empty.")
    try:
        zf = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, OSError) as err:
        raise KitError(f"Could not open {archive}: {err}")
    with zf:
        members = [m for m in zf.infolist() if not m.is_dir() and "__MACOSX" not in m.filename]
        if sum(m.file_size for m in members) > MAX_IMPORT:
            raise KitError("That zip unpacks to more than 2 GB, so it was not imported.")
        target.mkdir(parents=True, exist_ok=True)
        base = target.resolve()
        for m in members:
            dest = (base / PurePosixPath(m.filename.replace("\\", "/"))).resolve()
            if base not in dest.parents:
                raise KitError(f"The zip holds an unsafe path ({m.filename}), so it was not imported.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(m) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    entries = [p for p in target.iterdir()]
    if len(entries) == 1 and entries[0].is_dir():  # everything inside one folder
        inner = entries[0].rename(target / "__inner__")
        for p in list(inner.iterdir()):
            p.rename(target / p.name)
        inner.rmdir()
    adopt(target)
    return target


def adopt(root: Path) -> dict:
    """Make any LaTeX folder a SeruTeX project."""
    if (root / CONFIG).is_file():
        return load_config(root)
    main = find_main(root)
    source = tex.strip_comments(tex.read(root / main))
    for p in tex.source_files(root, main):
        source += tex.strip_comments(tex.read(p))
    engine = "xelatex" if re.search(r"\\usepackage(\[[^\]]*\])?\{(fontspec|polyglossia|unicode-math)\}", source) else "pdflatex"
    cfg = {"main": main, "engine": engine}
    (root / CONFIG).write_text(json.dumps(cfg, indent=2) + "\n", "utf-8")
    write_support_files(root, main)
    return cfg


# ---------------------------------------------------------------- snapshots
def project_files(root: Path) -> list[Path]:
    out = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if p.is_file() and not p.is_symlink() and not (set(rel.parts) & SKIP_DIRS):
            out.append(p)
    return out


TEXT_ENDINGS = (".tex", ".bib", ".cls", ".sty", ".bst", ".json", ".py")


def write_zip(root: Path, dest: Path, text_only: bool = False) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=5) as zf:
        for p in project_files(root):
            if p.resolve() != dest.resolve() and (not text_only or p.suffix.lower() in TEXT_ENDINGS):
                zf.write(p, p.relative_to(root).as_posix())
    return dest


def auto_snapshot(root: Path, every: int = 1800, keep: int = 48) -> str | None:
    """Save the text now and then without being asked. Figures are left out to stay small."""
    autos = sorted((root / ".snapshots").glob("*__auto.zip"))
    newest = max((p.stat().st_mtime for p in (root / ".snapshots").glob("*.zip")), default=0)
    if time.time() - newest < every:
        return None
    if not any(p.stat().st_mtime > newest for p in project_files(root) if p.suffix.lower() in TEXT_ENDINGS):
        return None
    for p in autos[:max(0, len(autos) - keep + 1)]:
        p.unlink()
    return snapshot(root, "auto", text_only=True)


def snapshot(root: Path, label: str = "", text_only: bool = False) -> str:
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    slug = re.sub(r"[^\w-]+", "-", label.strip())[:60].strip("-")
    name = stamp + (f"__{slug}" if slug else "") + ".zip"
    write_zip(root, root / ".snapshots" / name, text_only)
    return name


def snapshots(root: Path) -> list[dict]:
    out = []
    for p in sorted((root / ".snapshots").glob("*.zip"), reverse=True):
        stamp, _, label = p.stem.partition("__")
        out.append({"name": p.name, "when": stamp[:10] + " " + ":".join(re.findall("..", stamp[11:17])),
                    "label": label.replace("-", " ")})
    return out


def restore(root: Path, name: str) -> str:
    """Put a snapshot's files back. The current state is saved first; newer files are left alone."""
    source = root / ".snapshots" / Path(name).name
    if not source.is_file():
        raise KitError(f"No snapshot called {name}.")
    before = snapshot(root, "before restore")
    base = root.resolve()
    with zipfile.ZipFile(source) as zf:
        for m in zf.infolist():
            dest = (base / m.filename).resolve()
            if base in dest.parents:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(zf.read(m))
    return before


# ---------------------------------------------------------------- checks before submission
def graphic_paths(root: Path, texts: dict[Path, str]) -> list[Path]:
    paths = [root]
    for text in texts.values():
        for m in re.finditer(r"\\graphicspath\s*\{((?:\s*\{[^}]*\})+)\s*\}", text):
            paths += [root / d for d in re.findall(r"\{([^}]*)\}", m.group(1))]
    if any("{serutex}" in t for t in texts.values()):
        paths.append(root / "figures")
    return paths


def bib_files(root: Path, texts: dict[Path, str]) -> list[Path]:
    names: list[str] = []
    for text in texts.values():
        for m in re.finditer(r"\\(?:bibliography|addbibresource(?:\[[^\]]*\])?)\{([^}]+)\}", text):
            names += [n.strip() for n in m.group(1).split(",")]
    return [root / (n if n.endswith(".bib") else n + ".bib") for n in names]


def check(root: Path) -> list[dict]:
    """Problems worth fixing, most serious first: {level, message, file, line}."""
    cfg = load_config(root)
    files = tex.source_files(root, cfg["main"])
    texts = {p: tex.strip_comments(tex.read(p)) for p in files}
    issues: list[dict] = []

    def add(level, message, path=None, text="", pos=0):
        issues.append({"level": level, "message": message,
                       "file": path.relative_to(root).as_posix() if path else "",
                       "line": text.count("\n", 0, pos) + 1 if path else 0})

    labels: dict[str, int] = {}
    for text in texts.values():
        for m in tex.LABEL.finditer(text):
            labels[m.group(1)] = labels.get(m.group(1), 0) + 1
    keys: list[str] = []
    for bib in bib_files(root, texts):
        if bib.is_file():
            keys += tex.BIBKEY.findall(tex.read(bib))
        else:
            add("error", f"Bibliography file {bib.name} is missing")
    cited: set[str] = set()
    search = graphic_paths(root, texts)
    for p, text in texts.items():
        for m in tex.INCLUDE.finditer(text):
            if not tex.resolve_tex(root, m.group(1)) and "#" not in m.group(1):
                add("error", f"Included file {m.group(1)} is missing", p, text, m.start())
        for m in tex.GRAPHIC.finditer(text):
            name = " ".join(m.group(1).split())
            if "#" in name or "\\" in name:
                continue
            if not any((d / (name + ext)).is_file() for d in search for ext in ("", ".pdf", ".png", ".jpg", ".jpeg", ".eps")):
                add("error", f"Figure file {name} is missing", p, text, m.start())
        for m in tex.CITE.finditer(text):
            for key in (k.strip() for k in m.group(1).split(",")):
                cited.add(key)
                if keys and key and key != "*" and "#" not in key and key not in keys:
                    add("error", f"Citation {key} is not in your .bib file", p, text, m.start())
        for m in tex.REF.finditer(text):
            for key in (k.strip() for k in m.group(1).split(",")):
                if key and "#" not in key and key not in labels:
                    add("error", f"Reference to {key}, but nothing has that label", p, text, m.start())
        for m in re.finditer(r"(?<!command)(?<!command\{)\\(?:todo|aiDraft|myDraft)\b", text):
            add("warning", "Draft note still in the text", p, text, m.start())
        if p.name != cfg["main"]:
            for m in re.finditer(r"\\end\{document\}", text):
                add("warning", "\\end{document} inside an included file: anything after it is dropped", p, text, m.start())
        for m in re.finditer(r"\b(Your Name|Your thesis title|Your University|Month Year|Nama Lengkap|Judul Karya Ilmiah Anda|Universitas Anda)\b", text):
            add("warning", f"Placeholder still there: {m.group(1)}", p, text, m.start())
    for label, n in labels.items():
        if n > 1:
            add("warning", f"Label {label} is used {n} times")
    for key in sorted({k for k in keys if keys.count(k) > 1}):
        add("warning", f"Bibliography key {key} appears more than once")
    for bib in bib_files(root, texts):
        text = tex.read(bib) if bib.is_file() else ""
        marks = list(tex.BIBKEY.finditer(text))
        for m, end in zip(marks, [x.start() for x in marks[1:]] + [len(text)]):
            entry = text[m.start():end]
            gaps = [f for f, pattern in (("author", r"\b(author|editor|organization|institution)\s*="), ("year", r"\b(year|date)\s*=")) if not re.search(pattern, entry, re.I)]
            if gaps and m.group(1) in cited:
                add("warning", f"Reference {m.group(1)} has no {' or '.join(gaps)}", bib, text, m.end())
            if re.search(r"</?su[bp]>|<i>", entry):
                add("warning", f"Reference {m.group(1)} has web code such as <sup> in it, which will be printed", bib, text, m.end())
    report = tex.word_report(root, cfg["main"])
    for row in report["rows"]:
        if row["abstract"] and cfg["abstract_limit"] and row["words"] > cfg["abstract_limit"]:
            add("warning", f"Abstract is about {row['words']} words; the limit is {cfg['abstract_limit']}", root / row["file"])
    if cfg["word_limit"] and report["total"] > cfg["word_limit"]:
        add("warning", f"About {report['total']:,} words; the limit is {cfg['word_limit']:,}")
    waiting = sum(len(re.findall(r"(?m)^\s*%\s*\[COMMENT ", tex.read(p))) for p in files)
    if waiting:
        add("info", f"{waiting} comment(s) still open")
    unused = len(set(keys) - cited) if keys else 0
    if unused:
        add("info", f"{unused} of {len(set(keys))} references are never cited (they will not be printed)")
    return sorted(issues, key=lambda i: ("error", "warning", "info").index(i["level"]))
