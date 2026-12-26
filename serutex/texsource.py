"""Reading LaTeX source: comments, included files, words, labels, citation keys."""
from __future__ import annotations

import re
from pathlib import Path

INCLUDE = re.compile(r"\\(?:input|include|subfile)\s*\{([^}]+)\}")
CITE = re.compile(r"\\(?:[a-zA-Z]*cite[a-zA-Z]*)\*?\s*(?:\[[^\]]*\]\s*){0,2}\{([^}]+)\}")
REF = re.compile(r"\\(?:[Cc]ref|ref|eqref|autoref|pageref|nameref|[Cc]refrange)\*?\s*\{([^}]+)\}")
LABEL = re.compile(r"\\label\s*\{([^}]+)\}")
GRAPHIC = re.compile(r"\\includegraphics\*?\s*(?:\[[^\]]*\]\s*)?\{([^}]+)\}", re.S)
BIBKEY = re.compile(r"^\s*@(?!comment|string|preamble)\w+\s*\{\s*([^,\s]+)\s*,", re.M | re.I)
SKIP_ENVS = ("figure", "figure*", "table", "table*", "sidewaysfigure", "sidewaystable", "longtable",
             "equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*",
             "displaymath", "tikzpicture", "tabular", "tabularx", "lstlisting", "verbatim",
             "comment", "thebibliography")


def read(path: Path) -> str:
    """The text of a file, with Windows line endings turned into plain ones."""
    data = path.read_bytes()
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def strip_comments(text: str) -> str:
    """Blank out comments but keep line numbers unchanged."""
    return re.sub(r"(?<!\\)((?:\\\\)*)%.*", r"\1", text)


def resolve_tex(root: Path, name: str) -> Path | None:
    name = name.strip()
    for candidate in (root / name, root / (name + ".tex")):
        if candidate.is_file():
            return candidate
    return None


def source_files(root: Path, main: str) -> list[Path]:
    """The main file and everything it includes, in reading order."""
    found: list[Path] = []

    def visit(path: Path) -> None:
        if path in found:
            return
        found.append(path)
        for match in INCLUDE.finditer(strip_comments(read(path))):
            child = resolve_tex(root, match.group(1))
            if child:
                visit(child)

    start = root / main
    if start.is_file():
        visit(start)
    return found


def count_words(text: str) -> int:
    """Words of running text. Leaves out maths, floats and commands; an estimate, not an official count."""
    text = strip_comments(text)
    text = re.sub(r"\\end\{document\}.*", " ", text, flags=re.S)
    for env in SKIP_ENVS:
        e = re.escape(env)
        text = re.sub(r"\\begin\{%s\}.*?\\end\{%s\}" % (e, e), " ", text, flags=re.S)
    text = re.sub(r"\$\$.*?\$\$|\\\[.*?\\\]|\\\(.*?\\\)", " ", text, flags=re.S)
    text = re.sub(r"(?<!\\)\$[^$]*\$", " x ", text)
    text = CITE.sub(" ", text)
    text = REF.sub(" 1 ", text)
    text = re.sub(r"\\(?:label|input|include|bibliography|bibliographystyle|addbibresource|vspace|hspace|"
                  r"usepackage|documentclass|pagestyle|thispagestyle|pagenumbering|setcounter|"
                  r"addcontentsline|begin|end|url|includegraphics)\*?(?:\[[^\]]*\])?(?:\{[^{}]*\})*", " ", text)
    text = re.sub(r"\\(?:[`'^\"~=.]\s*\{?|[uvHtcdbrk](?:\s+|\s*\{))(\w)\}?", r"\1", text)
    text = re.sub(r"\\[a-zA-Z@]+\*?(?:\[[^\]]*\])?", " ", text)
    text = re.sub(r"[{}~\\&]|---?", " ", text)
    return len(re.findall(r"[^\W_][\w'’.,-]*", text))


def word_report(root: Path, main: str) -> dict:
    """Words per file. Front matter and appendices are listed but not added to the total."""
    main_text = strip_comments(read(root / main)) if (root / main).is_file() else ""
    app_at = main_text.find("\\appendix")
    bib_at = max(main_text.find("\\makebibliography"), main_text.find("\\bibliography{"),
                 main_text.find("\\printbibliography"))
    tail_at = min([p for p in (app_at, bib_at) if p >= 0] or [len(main_text)])
    tail_names = {resolve_tex(root, m.group(1)) for m in INCLUDE.finditer(main_text) if m.start() > tail_at}
    rows, total = [], 0
    for path in source_files(root, main)[1:]:
        text = read(path)
        n = count_words(text)
        is_abstract = bool(re.search(r"\\begin\{abstract\}|\\chapter\*?\{(Abstract|Abstrak)\}", strip_comments(text)))
        body = "\\chapter{" in strip_comments(text) and path not in tail_names
        counted = body or is_abstract
        if n == 0 or (not counted and "\\newcommand" in text) or path.name in ("info.tex", "preamble.tex"):
            continue
        rows.append({"file": path.relative_to(root).as_posix(), "words": n, "counted": counted, "abstract": is_abstract})
        total += n if counted else 0
    return {"rows": rows, "total": total}
