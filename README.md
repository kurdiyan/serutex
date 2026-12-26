# SeruTeX

Write a LaTeX thesis on your own computer. Free, offline, no account, no compile time limit.
Files on the left, text in the middle, PDF on the right.

*Seru is Indonesian for fun. By Coretan Kaki.* | [Bahasa Indonesia](README.id.md)

![The SeruTeX editor: files, LaTeX text and PDF side by side](docs/screenshot.png)

## Start

1. Install Python and LaTeX: [docs/INSTALL.md](docs/INSTALL.md).
2. Download this repo (**Code > Download ZIP**, then unzip) or clone it.
3. Double-click `start-windows.bat` or `start-mac.command`. On Linux, run `./start-linux.sh`.

Your browser opens. Start a thesis from a template, or import the source zip of a project you have in Overleaf.

## What it does

| You want to | Use |
|---|---|
| Work through a long thesis quickly | **This chapter**: builds only the open chapter and keeps the numbering |
| Understand an error | **Problems**: each error comes with the line, a plain explanation and, usually, the cause |
| Show a supervisor what changed | **Versions > Compare**, then **PDF with changes marked** |
| Leave or answer comments | **Insert > Comment** and **Comments**. They stay in the file but are never printed |
| Work with someone who uses Word | **Share > Word copy** |
| Go back to an older text | **Versions**. The text is also saved by itself, at most every half hour, while you work |
| Add a reference | **Insert > Reference by DOI**, or keep using Zotero to export `references.bib` |
| Make a table | **Insert > Table from Excel**: paste the cells |
| Add a picture | Drop it on the file list, or paste it into the text |
| Find something anywhere | **Search** |
| See what is still missing | **Check thesis**: figures, citations, labels, leftover notes, word limits |
| Write with someone else | **Sync**, through your own private GitHub repo |

Not included: two people typing in the same file at the same moment. For that, use VS Code with Live Share.

## Templates

| Name | For | Main settings |
|---|---|---|
| `uk` | UK universities | A4, 40 mm left margin, 1.5 spacing |
| `uea` | University of East Anglia PhD (unofficial) | Required statements, 300-word abstract, 100,000-word limit |
| `us` | US universities | Letter, 1 inch margins, double spacing, committee list |
| `au` | Australian universities | A4, 1.5 spacing, originality declaration |
| `id-skripsi` | Indonesia, S1 | A4, 4-3-3-3 cm, 1.5 spacing, BAB I, lembar pengesahan |
| `id-tesis` | Indonesia, S2 | As above, with a larger examination board |
| `id-disertasi` | Indonesia, S3 | As above, with promotor and ko-promotor |

These are starting points. Universities differ and change their rules, so compare the first PDF with your own handbook.
To add yours, see [docs/ADD_A_TEMPLATE.md](docs/ADD_A_TEMPLATE.md).

## Where to type

| File | What goes in it |
|---|---|
| `info.tex` | Title, name, supervisors, degree, date. Margins and spacing can be changed here too |
| `chapters/` | Your chapters |
| `frontmatter/` | Abstract, acknowledgements, declaration |
| `references.bib` | References |
| `figures/` | Pictures |
| `main.tex` | The order of the parts. Edit it only to add or remove a chapter |

## VS Code

Open your thesis folder (`projects/your-thesis`) in [VS Code](https://code.visualstudio.com/) and accept the suggested
extensions. Saving a file rebuilds the PDF. You can switch between VS Code and the browser at any time.

## Backups and working together

Theses live in `projects/`, which Git ignores, so they never end up in this shared repo. Saved versions sit on the same disk
as the thesis, so **they are not a backup**. Give your thesis its own **private** GitHub repo:

```
cd projects/my-thesis
git init
git add .
git commit -m "First version"
gh repo create my-thesis --private --source . --push
```

The **Sync** button then appears. It sends your work and fetches the other person's. If you both changed the same lines,
it stops and overwrites nothing.

## Commands

`python thesis.py --help` lists them all: `new`, `import`, `build`, `watch`, `check`, `words`, `snapshot`, `history`, `compare`,
`restore`, `doi`, `word`, `comments`, `sync`, `zip`, `doctor`. On Mac and Linux, type `python3`.

## Licence

MIT. Independent of Overleaf and of every university named here. Details, credits, privacy and responsible use:
[docs/LEGAL.md](docs/LEGAL.md).
