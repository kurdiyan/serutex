"""Command line: python thesis.py <command>"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import __version__, build as builder, project as pj, review, texsource as tex
from .project import KitError


def locate(name: str | None) -> Path:
    """A project by name (inside projects/), by path, or the current folder."""
    if not name:
        here = Path.cwd()
        if (here / pj.CONFIG).is_file():
            return here
        only = [p.parent for p in pj.PROJECTS.glob(f"*/{pj.CONFIG}")]
        if len(only) == 1:
            return only[0]
        names = ", ".join(sorted(p.name for p in only)) or "none yet"
        raise KitError(f"Which project? Add its name to the command. Projects here: {names}")
    for candidate in (pj.PROJECTS / name, Path(name).expanduser()):
        if candidate.is_dir():
            return candidate.resolve()
    raise KitError(f"No project called {name!r}. See: python thesis.py list")


def target_for(name: str) -> Path:
    path = Path(name).expanduser()
    return path if path.is_absolute() or len(path.parts) > 1 else pj.PROJECTS / pj.safe_name(name)


def show(issues: list[dict], limit: int = 40) -> None:
    for i in issues[:limit]:
        where = f"{i['file']}:{i['line']}  " if i["file"] and i["line"] else (f"{i['file']}  " if i["file"] else "")
        print(f"  {i['level'].upper():8}{where}{i['message']}")
        if i.get("hint"):
            print(f"{'':10}{builder.HINT_TEXT[i['hint']]}")
    if len(issues) > limit:
        print(f"  ... and {len(issues) - limit} more")


def cmd_new(a):
    details = {"thesisauthor": a.author, "thesistitle": a.title, "university": a.university}
    root = pj.new_project(target_for(a.name), a.template, details)
    print(f"Created {root}\nNext: python thesis.py open {a.name}")


def cmd_import(a):
    source = Path(a.source).expanduser()
    root = target_for(a.name or source.stem)
    pj.import_zip(source, root)
    print(f"Imported into {root}. Main file: {pj.load_config(root)['main']}\nNext: python thesis.py open {root.name}")


def cmd_build(a):
    result = builder.build(locate(a.project), on_step=lambda s: print(f"  running {s} ..."), only=a.only)
    show(result["issues"])
    if result["made"]:
        print(f"PDF: {result['pdf']}  ({result['seconds']} s)")
    return 0 if result["ok"] else 1


def cmd_watch(a):
    root = locate(a.project)
    print(f"Watching {root}. Save a file to rebuild; press Ctrl+C to stop.")
    last = None
    while True:
        state = {p: p.stat().st_mtime_ns for p in pj.project_files(root)
                 if p.suffix.lower() in (".tex", ".bib", ".cls", ".sty", ".png", ".jpg", ".pdf", ".eps")}
        if state != last:
            last = state
            try:
                result = builder.build(root)
                print(time.strftime("%H:%M:%S"), "done" if result["ok"] else "problems:", f"({result['seconds']} s)")
                show([i for i in result["issues"] if i["level"] != "info"], 10)
            except KitError as err:
                print(err)
        time.sleep(1)


def cmd_open(a):
    from .server import serve
    serve(locate(a.project) if a.project else None, port=a.port, browser=not a.no_browser)


def cmd_words(a):
    root = locate(a.project)
    cfg = pj.load_config(root)
    report = tex.word_report(root, cfg["main"])
    for r in report["rows"]:
        print(f"  {r['words']:>8,}  {r['file']}{'' if r['counted'] else '  (not in the total)'}")
    limit = f" of {cfg['word_limit']:,}" if cfg["word_limit"] else ""
    print(f"  {report['total']:>8,}  total{limit}. An estimate of running text: no maths, captions or tables.")
    if cfg.get("count_note"):
        print("  " + cfg["count_note"])


def cmd_check(a):
    issues = pj.check(locate(a.project))
    show(issues, 200)
    errors = sum(i["level"] == "error" for i in issues)
    print(f"{errors} to fix, {len(issues) - errors} to look at." if issues else "Nothing found.")
    return 1 if errors else 0


def cmd_snapshot(a):
    print("Saved", pj.snapshot(locate(a.project), a.message))


def cmd_history(a):
    for s in pj.snapshots(locate(a.project)) or []:
        print(f"  {s['when']}  {s['label']:30}  {s['name']}")


def cmd_restore(a):
    before = pj.restore(locate(a.project), a.snapshot)
    print(f"Restored. The version from just before is kept as {before}")


def cmd_compare(a):
    root = locate(a.project)
    result = review.compare(root, a.snapshot)
    for c in result["changes"]:
        text = "".join({"same": t, "del": f"[-{t}-]", "add": f"{{+{t}+}}"}[k] for k, t in c["parts"])
        print(f"{c['file']}:{c['line']}\n  " + text.strip().replace("\n", "\n  "))
    print(f"{result['added']} words added, {result['removed']} removed.")
    if a.pdf:
        built = review.changes_pdf(root, a.snapshot)
        print("PDF:", built["pdf"])


def cmd_doi(a):
    got = review.add_doi(locate(a.project), a.doi)
    print(("Added. " if got["new"] else "Already in your references. ") + f"Cite it with \\citep{{{got['key']}}}")


def cmd_word(a):
    print("Wrote", review.word_copy(locate(a.project)))


def cmd_comments(a):
    for c in review.comments(locate(a.project)):
        print(f"  {c['file']}:{c['line']}  {c['who']} {c['when']}: {c['text']}")


def cmd_sync(a):
    print(f"Synced. {review.sync(locate(a.project))['received']} new change(s) received.")


def cmd_zip(a):
    root = locate(a.project)
    print("Wrote", pj.write_zip(root, Path.cwd() / f"{root.name}-source.zip"), "(can be uploaded to Overleaf)")


def cmd_list(a):
    print("Templates:")
    for key, meta in pj.templates().items():
        print(f"  {key:14}{meta['name']}\n{'':16}{meta['note']}")
    print("Projects:")
    for p in sorted(pj.PROJECTS.glob(f"*/{pj.CONFIG}")):
        print("  " + p.parent.name)


def cmd_doctor(a):
    missing = False
    for name, ok, why in builder.doctor():
        print(f"  {'ok     ' if ok else 'MISSING'}  {name:16}{why}")
        missing |= not ok
    if missing:
        print("How to install what is missing: docs/INSTALL.md")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="thesis.py", description="Write a LaTeX thesis on your own computer. "
                                "With no command, opens the app in your browser.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command")

    def add(name, func, text, project=True):
        s = sub.add_parser(name, help=text, description=text)
        s.set_defaults(func=func)
        if project:
            s.add_argument("project", nargs="?", help="project name or folder")
        return s

    s = add("open", cmd_open, "open the editor in your browser")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--no-browser", action="store_true")
    s = add("new", cmd_new, "start a thesis from a template", project=False)
    s.add_argument("name")
    s.add_argument("-t", "--template", default="uk", choices=list(pj.templates()))
    for flag in ("author", "title", "university"):
        s.add_argument(f"--{flag}", default="")
    s = add("import", cmd_import, "bring in a zip downloaded from Overleaf", project=False)
    s.add_argument("source", help="the .zip file")
    s.add_argument("name", nargs="?", help="name for the project")
    s = add("build", cmd_build, "make the PDF")
    s.add_argument("--only", metavar="CHAPTER", help="one chapter only, for example chapters/04-results.tex")
    add("watch", cmd_watch, "make the PDF every time a file is saved")
    add("words", cmd_words, "count words per chapter")
    add("check", cmd_check, "look for missing figures, citations, labels and leftover notes")
    s = add("snapshot", cmd_snapshot, "save a version you can return to")
    s.add_argument("-m", "--message", default="")
    add("history", cmd_history, "list saved versions")
    s = add("restore", cmd_restore, "go back to a saved version", project=False)
    s.add_argument("snapshot")
    s.add_argument("project", nargs="?")
    s = add("compare", cmd_compare, "show what changed since a saved version", project=False)
    s.add_argument("snapshot", help="a name from the history command")
    s.add_argument("project", nargs="?")
    s.add_argument("--pdf", action="store_true", help="also make a PDF with the changes marked")
    s = add("doi", cmd_doi, "add a reference by its DOI", project=False)
    s.add_argument("doi")
    s.add_argument("project", nargs="?")
    add("word", cmd_word, "make a Word copy, for a supervisor who comments in Word")
    add("comments", cmd_comments, "list the comments in the thesis")
    add("sync", cmd_sync, "send to and fetch from the thesis's own GitHub repo")
    add("zip", cmd_zip, "pack the source, for Overleaf or a supervisor")
    add("list", cmd_list, "show templates and projects", project=False)
    add("doctor", cmd_doctor, "check that LaTeX is installed", project=False)
    for stream in (sys.stdout, sys.stderr):  # older Windows consoles cannot print every letter
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    args = p.parse_args(argv)
    if not args.command:
        args = p.parse_args(["open"])
    try:
        return args.func(args) or 0
    except KitError as err:
        print(f"Error: {err}")
        return 1
    except KeyboardInterrupt:
        print()
        return 0
