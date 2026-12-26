# Installing

LaTeX is a large download (several GB in full). Use good wifi and allow an hour or more.

## Windows

Open **Terminal** (press the Windows key, type `terminal`) and run:

```
winget install Python.Python.3.13
winget install JohnMacFarlane.Pandoc
```

Then install LaTeX. Choose one:

- **TeX Live (recommended):** <https://tug.org/texlive/windows.html>. Everything is included.
- **MiKTeX (smaller):** `winget install MiKTeX.MiKTeX`. Open MiKTeX Console, check for updates, and set missing packages
  to install **Always**. Marked-up changes and the VS Code build button then also need Strawberry Perl
  (`winget install StrawberryPerl.StrawberryPerl`).

For VS Code and syncing (optional): `winget install Microsoft.VisualStudioCode Git.Git`

Restart the computer, then double-click `start-windows.bat`. If Windows shows a blue "protected your PC" box, that is because
the file came from the internet. You can open it in Notepad first to see what it does, then choose **More info > Run anyway**.

## Mac

1. Python: <https://www.python.org/downloads/>. Afterwards run **Install Certificates.command** in the new Python folder,
   which adding references by DOI needs.
2. LaTeX: MacTeX from <https://tug.org/mactex/>. Pandoc (optional): <https://pandoc.org/installing.html>.
3. If the Mac refuses to open `start-mac.command`, open Terminal in this folder and run `python3 thesis.py`.

## Linux (Debian, Ubuntu)

```
sudo apt install latexmk latexdiff pandoc biber ghostscript cm-super tex-gyre texlive-latex-extra texlive-bibtex-extra texlive-fonts-extra texlive-plain-generic texlive-science texlive-lang-other
```

## Check

Run `python thesis.py doctor` in this folder. Everything not marked optional should say ok.

## Without installing anything

On GitHub, choose **Code > Codespaces** on this repo. It opens VS Code in the browser and installs LaTeX there.
GitHub gives a limited number of free hours a month.
