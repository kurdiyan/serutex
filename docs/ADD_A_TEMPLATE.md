# Adding a university

1. Copy the nearest folder in `templates/`, for example `uk` to `reading` or `id-tesis` to `ui-tesis`.
2. Edit `template.json`: the name, the limits, and `source`, a link to the official rules.
3. Edit `info.tex`: the university, and any layout difference:

   ```latex
   \setmargins{40mm}{20mm}{25mm}{25mm}   % left, right, top, bottom
   \setlinespacing{1.65}                 % about double
   ```

4. Edit `main.tex` for the order of the front pages. For an extra page, add a file in `frontmatter/`:

   ```latex
   \begin{frontpage}{Page title}
   Text.
   \end{frontpage}
   ```

5. Run `python -m unittest discover -s tests`, which builds every template, then send a pull request.

A template is made of three layers, and later layers win: `_shared`, then the one named in `inherits`
(`_english` or `_indonesian`), then the template's own folder. So keep only the files that differ.

Options for `\documentclass[...]{serutex}`:

| Kind | Values |
|---|---|
| Region | `uk` `uea` `us` `au` `id` |
| Level (Indonesia) | `skripsi` `tesis` `disertasi` |
| Font | `times` `charter` `palatino` `latinmodern` |
| Citations | `authoryear` `numeric` |
| Other | `twoside` for double-sided printing, `bluelinks` for blue links |

Do not add university logos unless the university allows it.

Please read [LEGAL.md](LEGAL.md#if-you-contribute) before sending one in.
