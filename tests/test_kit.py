"""python -m unittest discover -s tests    (building the PDFs is skipped if LaTeX is missing)"""
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from serutex import build, project as pj, review, texsource as tex  # noqa: E402

HAS_TEX = bool(build.find_tool("pdflatex") and build.find_tool("biber"))


class Kit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_details_are_escaped(self):
        root = pj.new_project(self.dir / "a", "uk", {"thesistitle": r"50% of A & B \ {x}"})
        self.assertIn(r"\thesistitle{50\% of A \& B \textbackslash{} \{x\}}", (root / "info.tex").read_text("utf-8"))

    def test_existing_folder_is_not_overwritten(self):
        pj.new_project(self.dir / "a", "uk")
        with self.assertRaises(pj.KitError):
            pj.new_project(self.dir / "a", "us")

    def test_word_count(self):
        text = "One two % three\n$x$ \\textbf{four} \\citep{a,b}\n\\begin{equation}x y z\\end{equation} five."
        self.assertEqual(tex.count_words(text), 5)

    def test_check_finds_problems(self):
        root = pj.new_project(self.dir / "a", "uk")
        chapter = root / "chapters/02-literature.tex"
        chapter.write_text("\\chapter{X}\n\\citep{nobody2020} \\ref{fig:none}\n\\includegraphics{gone.png}\n", "utf-8")
        text = " | ".join(i["message"] for i in pj.check(root))
        for expected in ("nobody2020", "fig:none", "gone.png", "Your Name"):
            self.assertIn(expected, text)

    def test_snapshot_and_restore(self):
        root = pj.new_project(self.dir / "a", "uk")
        name, target = pj.snapshot(root, "first"), root / "chapters/01-introduction.tex"
        before = target.read_text("utf-8")
        target.write_text("changed", "utf-8")
        pj.restore(root, name)
        self.assertEqual(target.read_text("utf-8"), before)
        self.assertEqual(len(pj.snapshots(root)), 2)

    def test_import_rejects_unsafe_zip(self):
        bad = self.dir / "bad.zip"
        with zipfile.ZipFile(bad, "w") as zf:
            zf.writestr("../outside.tex", "x")
        with self.assertRaises(pj.KitError):
            pj.import_zip(bad, self.dir / "in")
        self.assertFalse((self.dir / "outside.tex").exists())

    def test_import_finds_main_file(self):
        good = self.dir / "good.zip"
        with zipfile.ZipFile(good, "w") as zf:
            zf.writestr("thesis/book.tex", "\\documentclass{book}\n\\begin{document}Hi\\end{document}")
        root = pj.import_zip(good, self.dir / "in")
        self.assertEqual(pj.load_config(root)["main"], "book.tex")

    def test_comments_are_listed_and_not_counted(self):
        root = pj.new_project(self.dir / "a", "uk")
        path = root / "chapters/02-literature.tex"
        before = tex.count_words(tex.read(path))
        path.write_text("% [COMMENT Ani B 2026-12-26] Is this right?\n" + tex.read(path), "utf-8")
        self.assertEqual(tex.count_words(tex.read(path)), before)
        self.assertEqual([(c["who"], c["line"], c["text"]) for c in review.comments(root)], [("Ani B", 1, "Is this right?")])

    def test_compare_versions(self):
        root = pj.new_project(self.dir / "a", "uk")
        name, path = pj.snapshot(root), root / "chapters/02-literature.tex"
        path.write_text(tex.read(path).replace("Group studies by idea", "Group papers by idea"), "utf-8")
        result = review.compare(root, name)
        self.assertEqual((result["added"], result["removed"], len(result["changes"])), (1, 1, 1))
        self.assertIn(["del", "studies"], result["changes"][0]["parts"])

    def test_windows_line_endings(self):
        root = pj.new_project(self.dir / "a", "uk")
        path = root / "chapters/02-literature.tex"
        name = pj.snapshot(root)
        path.write_bytes(tex.read(path).replace("\n", "\r\n").encode("utf-8"))
        self.assertNotIn("\r", tex.read(path))
        self.assertEqual(review.compare(root, name)["changes"], [])
        path.write_bytes(tex.read(path).replace("Group studies", "Group papers").replace("\n", "\r\n").encode("utf-8"))
        result = review.compare(root, name)
        self.assertEqual((result["added"], result["removed"], len(result["changes"])), (1, 1, 1))

    def test_doi_makes_a_clean_key_and_finds_duplicates(self):
        root = pj.new_project(self.dir / "a", "uk")
        reply = " @article{Peatman_2014, title={Propagation}, volume={140}, DOI={10.1002/qj.2161}, author={Peatman, Simon C. and Matthews, Adrian J.}, year={2014} }"
        # doi.org writes names either way round
        for doi, entry, key in (("https://doi.org/10.1002/qj.9999", reply.replace("Peatman, Simon C.", "Simon C. Peatman"), "peatman2014"),
                                ("10.1002/qj.9998", reply.replace("Peatman, Simon C.", "Simon C. Peatman"), "peatman2014b")):
            self.assertEqual(review.add_doi(root, doi, fetch=lambda d: entry), {"key": key, "new": True})
        got = review.add_doi(root, "doi:10.1002/qj.3803", fetch=lambda d: self.fail("should not download"))
        self.assertEqual(got, {"key": "hersbach2020", "new": False})
        with self.assertRaises(pj.KitError):
            review.add_doi(root, "hello")

    def test_automatic_version(self):
        root = pj.new_project(self.dir / "a", "uk")
        self.assertIsNotNone(pj.auto_snapshot(root))
        self.assertIsNone(pj.auto_snapshot(root))

    @unittest.skipUnless(shutil.which("git"), "Git is not installed")
    def test_sync_between_two_people(self):
        def git(where, *args):
            subprocess.run(["git", *args], cwd=where, check=True, capture_output=True)
        a = pj.new_project(self.dir / "a", "uk")
        (self.dir / "hub").mkdir()
        git(self.dir / "hub", "init", "--bare", "-b", "main")
        git(a, "init", "-b", "main")
        git(a, "remote", "add", "origin", str(self.dir / "hub"))
        for where in (a,):
            git(where, "config", "user.name", "A"), git(where, "config", "user.email", "a@example.org")
        review.sync(a)
        git(self.dir, "clone", str(self.dir / "hub"), "b")
        b = self.dir / "b"
        git(b, "config", "user.name", "B"), git(b, "config", "user.email", "b@example.org")
        one, two = "chapters/02-literature.tex", "chapters/05-conclusion.tex"
        (b / one).write_text("\\chapter{B}\n", "utf-8")
        review.sync(b)
        (a / two).write_text("\\chapter{A}\n", "utf-8")
        self.assertEqual(review.sync(a)["received"], 1)
        self.assertEqual(tex.read(a / one).strip(), "\\chapter{B}")
        # both change the same line: nothing is overwritten
        review.sync(b)
        (a / one).write_text("\\chapter{Mine}\n", "utf-8")
        (b / one).write_text("\\chapter{Yours}\n", "utf-8")
        review.sync(b)
        with self.assertRaises(pj.KitError):
            review.sync(a)
        self.assertEqual(tex.read(a / one).strip(), "\\chapter{Mine}")

    @unittest.skipUnless(HAS_TEX, "LaTeX is not installed")
    def test_one_chapter_and_marked_changes(self):
        root = pj.new_project(self.dir / "a", "uea")
        self.assertFalse(build.build(root, only="chapters/04-results.tex")["only"])  # nothing to number from yet
        part = build.build(root, only="chapters/04-results.tex")
        self.assertTrue(part["only"] and part["ok"], part["issues"])
        self.assertTrue(build.build(root)["ok"])
        text = review._for_word(root, "main.tex")
        self.assertIn("Chapter 2 reviews previous work", text)
        self.assertIn("Figure 4.1 is an example figure", text)
        if build.find_tool("latexdiff"):
            name, path = pj.snapshot(root), root / "chapters/02-literature.tex"
            path.write_text(tex.read(path).replace("Group studies", "Always group papers"), "utf-8")
            self.assertTrue(review.changes_pdf(root, name)["made"])

    @unittest.skipUnless(HAS_TEX, "LaTeX is not installed")
    def test_every_template_builds(self):
        for name in pj.templates():
            with self.subTest(template=name):
                result = build.build(pj.new_project(self.dir / name, name))
                bad = [i for i in result["issues"] if i["level"] != "info"]
                self.assertTrue(result["ok"], bad)
                self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
