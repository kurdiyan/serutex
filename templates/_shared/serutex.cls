% serutex.cls - one thesis class for UK, UEA, US, Australian and Indonesian theses.
% Part of SeruTeX. MIT licence.
%
% \documentclass[REGION, LEVEL, ...]{serutex}
%   REGION  uk | uea | us | au | id           (default uk)
%   LEVEL   skripsi | tesis | disertasi       (Indonesian only)
%   FONT    times | charter | palatino | latinmodern   (default times)
%   CITING  authoryear | numeric              (default authoryear)
%   bluelinks for clickable links in blue (default: black, right for print)
%   twoside for double-sided printing; anything else is passed to report.cls
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{serutex}[2026/12/26 v1.0 Multi-region thesis class]
\RequirePackage{etoolbox}
\RequirePackage{iftex}

% ---------------------------------------------------------------- options
\newcommand\tk@region{uk}
\newcommand\tk@level{disertasi}
\newcommand\tk@font{times}
\newcommand\tk@cite{authoryear}
\newcommand\tk@paper{a4paper}
\newif\iftk@id
\newif\iftk@blue
\DeclareOption{uk}{\renewcommand\tk@region{uk}}
\DeclareOption{uea}{\renewcommand\tk@region{uea}}
\DeclareOption{us}{\renewcommand\tk@region{us}\renewcommand\tk@paper{letterpaper}}
\DeclareOption{au}{\renewcommand\tk@region{au}}
\DeclareOption{id}{\renewcommand\tk@region{id}\tk@idtrue}
\DeclareOption{skripsi}{\renewcommand\tk@level{skripsi}}
\DeclareOption{tesis}{\renewcommand\tk@level{tesis}}
\DeclareOption{disertasi}{\renewcommand\tk@level{disertasi}}
\DeclareOption{times}{\renewcommand\tk@font{times}}
\DeclareOption{charter}{\renewcommand\tk@font{charter}}
\DeclareOption{bluelinks}{\tk@bluetrue}
\DeclareOption{palatino}{\renewcommand\tk@font{palatino}}
\DeclareOption{latinmodern}{\renewcommand\tk@font{latinmodern}}
\DeclareOption{authoryear}{\renewcommand\tk@cite{authoryear}}
\DeclareOption{numeric}{\renewcommand\tk@cite{numeric}}
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{report}}
\ProcessOptions\relax
\LoadClass[12pt,\tk@paper]{report}

\newcommand\tk@ifregion[3]{\ifdefstring{\tk@region}{#1}{#2}{#3}}

% ---------------------------------------------------------------- language
\iftk@id
  \RequirePackage[english,bahasai]{babel}
  \newcommand\tk@english{english}
\else
  \tk@ifregion{us}{\RequirePackage[american]{babel}}{%
  \tk@ifregion{au}{\RequirePackage[australian]{babel}}{%
    \RequirePackage[british]{babel}}}
\fi

% ---------------------------------------------------------------- fonts
\RequirePackage{amsmath,amsthm}
\ifPDFTeX
  \RequirePackage[T1]{fontenc}
  \RequirePackage[utf8]{inputenc}
  \RequirePackage{textcomp}
  \IfFileExists{lmodern.sty}{\AtBeginDocument{\renewcommand\ttdefault{lmtt}}}{}
  \ifdefstring{\tk@font}{times}{%
    \IfFileExists{newtxtext.sty}
      {\RequirePackage{newtxtext}\RequirePackage{newtxmath}}
      {\RequirePackage{amssymb}\RequirePackage{mathptmx}}}{}
  \ifdefstring{\tk@font}{palatino}{\RequirePackage{amssymb}\RequirePackage{mathpazo}}{}
  \ifdefstring{\tk@font}{charter}{%
    \IfFileExists{XCharter.sty}{\RequirePackage{XCharter}}{\RequirePackage{charter}}%
    \IfFileExists{newtxmath.sty}{\RequirePackage[charter]{newtxmath}}{\RequirePackage{amssymb}}}{}
  \ifdefstring{\tk@font}{latinmodern}{\RequirePackage{amssymb}\RequirePackage{lmodern}}{}
\else
  \RequirePackage{amssymb}
  \RequirePackage{fontspec}
  \ifdefstring{\tk@font}{times}{\IfFontExistsTF{Times New Roman}
    {\setmainfont{Times New Roman}}{\setmainfont{TeX Gyre Termes}}}{}
  \ifdefstring{\tk@font}{palatino}{\setmainfont{TeX Gyre Pagella}}{}
\fi
\RequirePackage{microtype}

% ---------------------------------------------------------------- page layout
\RequirePackage{geometry}
% \setmargins{left}{right}{top}{bottom}
\newcommand\setmargins[4]{\geometry{left=#1,right=#2,top=#3,bottom=#4}}
\RequirePackage{setspace}
\newcommand\setlinespacing[1]{\AtBeginDocument{\setstretch{#1}}}
% setstretch 1.25 gives "one-and-a-half" and 1.655 "double" at 12pt
\newcommand\onehalflines{\AtBeginDocument{\onehalfspacing}}
\newcommand\doublelines{\AtBeginDocument{\doublespacing}}
\tk@ifregion{uk} {\setmargins{40mm}{20mm}{25mm}{25mm}\onehalflines}{}
\tk@ifregion{uea}{\setmargins{35mm}{20mm}{25mm}{25mm}\onehalflines}{}
\tk@ifregion{us} {\setmargins{1in}{1in}{1in}{1in}\doublelines}{}
\tk@ifregion{au} {\setmargins{40mm}{30mm}{25mm}{25mm}\onehalflines}{}
\tk@ifregion{id} {\setmargins{4cm}{3cm}{3cm}{3cm}\onehalflines}{}
\setlength\parindent{1.5em}
\iftk@id\setlength\parindent{1.25cm}\fi
\setlength\headheight{15pt}
\setlength\emergencystretch{2em}
\clubpenalty=10000 \widowpenalty=10000

% ---------------------------------------------------------------- everyday packages
\RequirePackage{graphicx}
\graphicspath{{figures/}}
\RequirePackage{xcolor}
\RequirePackage{array,booktabs,tabularx,longtable,multirow}
\RequirePackage{caption,subcaption}
\captionsetup{font={small,stretch=1.1},labelfont=bf,skip=8pt}
\RequirePackage{siunitx}
\RequirePackage{enumitem}
\RequirePackage{pdflscape}
\RequirePackage{listings}
\lstset{basicstyle=\ttfamily\small,breaklines=true,frame=single,
  rulecolor=\color{black!25},commentstyle=\color{black!55},columns=fullflexible}
\iftk@id\sisetup{output-decimal-marker={,}}\fi

% ---------------------------------------------------------------- headings
\RequirePackage{titlesec,titletoc}
\newif\iftk@appendix
\newcommand\tk@chapword{\iftk@appendix LAMPIRAN\else BAB\fi}
\iftk@id
  % BAB I / PENDAHULUAN, centred; sections stay 1.1, figures 1.1
  \renewcommand\thechapter{\Roman{chapter}}
  \newcommand\tk@num{\arabic{chapter}}
  \renewcommand\thesection{\tk@num.\arabic{section}}
  \renewcommand\thefigure{\tk@num.\arabic{figure}}
  \renewcommand\thetable{\tk@num.\arabic{table}}
  \renewcommand\theequation{\tk@num.\arabic{equation}}
  \titleformat{\chapter}[display]{\normalfont\large\bfseries\centering}
    {\tk@chapword\ \thechapter}{0.4em}{\MakeUppercase}
  \titlespacing*{\chapter}{0pt}{-10pt}{24pt}
  \newcommand\tk@tocword{BAB}
  \titlecontents{chapter}[0pt]{\addvspace{8pt}\bfseries}
    {\tk@tocword\ \thecontentslabel\quad}{}{\titlerule*[0.6pc]{.}\contentspage}
\else
  \tk@ifregion{us}{%
    \titleformat{\chapter}[display]{\normalfont\large\bfseries\centering}
      {\MakeUppercase{\chaptertitlename}\ \thechapter}{0.4em}{\Large}
    \titlespacing*{\chapter}{0pt}{0pt}{24pt}}{%
    \titleformat{\chapter}[display]{\normalfont\bfseries}
      {\large\color{black!60}\chaptertitlename\ \thechapter}{0.4em}{\huge}
    \titlespacing*{\chapter}{0pt}{10pt}{28pt}}
\fi
\titleformat{\section}{\normalfont\large\bfseries}{\thesection}{0.8em}{}
\titleformat{\subsection}{\normalfont\normalsize\bfseries}{\thesubsection}{0.8em}{}
\titleformat{\subsubsection}{\normalfont\normalsize\bfseries\itshape}{\thesubsubsection}{0.8em}{}
\setcounter{secnumdepth}{3}
\setcounter{tocdepth}{2}
\let\tk@origappendix\appendix
\renewcommand\appendix{\tk@origappendix\tk@appendixtrue
  \iftk@id
    \gdef\thechapter{\Alph{chapter}}\gdef\tk@num{\Alph{chapter}}%
    \addtocontents{toc}{\protect\tk@tocappendix}%
  \fi}
\newcommand\tk@tocappendix{\gdef\tk@tocword{LAMPIRAN}}

% ---------------------------------------------------------------- page numbers
\RequirePackage{fancyhdr}
\fancypagestyle{plain}{\fancyhf{}\fancyfoot[C]{\thepage}\renewcommand\headrulewidth{0pt}}
\fancypagestyle{tkmain}{\fancyhf{}\renewcommand\headrulewidth{0pt}%
  \iftk@id
    \if@twoside\fancyhead[LE,RO]{\thepage}\else\fancyhead[R]{\thepage}\fi
  \else
    \fancyfoot[C]{\thepage}%
  \fi}
\newcommand\frontmatter{\cleardoublepage\pagenumbering{roman}\pagestyle{plain}}
\newcommand\mainmatter{\cleardoublepage\pagenumbering{arabic}\pagestyle{tkmain}}
\newcommand\backmatter{\cleardoublepage}

% ---------------------------------------------------------------- details (set in info.tex)
\newcommand\tk@def[2]{\csgdef{tk@#1}{#2}}
\newcommand\tk@use[1]{\csuse{tk@#1}}
\newcommand\tk@ifset[2]{\ifcsvoid{tk@#1}{}{#2}}
\newcommand\thesistitle[1]{\tk@def{title}{#1}}
\newcommand\thesistitleEN[1]{\tk@def{titleEN}{#1}}   % Indonesian theses: English title
\newcommand\thesisauthor[1]{\tk@def{author}{#1}}
\newcommand\studentid[1]{\tk@def{sid}{#1}}
\newcommand\degree[1]{\tk@def{degree}{#1}}
\newcommand\university[1]{\tk@def{university}{#1}}
\newcommand\faculty[1]{\tk@def{faculty}{#1}}
\newcommand\department[1]{\tk@def{department}{#1}}
\newcommand\city[1]{\tk@def{city}{#1}}
\newcommand\submitdate[1]{\tk@def{date}{#1}}
\newcommand\submityear[1]{\tk@def{year}{#1}}
\newcommand\defencedate[1]{\tk@def{defence}{#1}}
\newcommand\keywords[1]{\tk@def{keywords}{#1}}
\newcommand\keywordsEN[1]{\tk@def{keywordsEN}{#1}}
\newcommand\universitylogo[2][30mm]{\tk@def{logo}{\includegraphics[height=#1]{#2}}}
\newcommand\copyrightnotice[1]{\tk@def{notice}{#1}}
\newcommand\wordcount[1]{\tk@def{words}{#1}}
\newcommand\thewordcount{\tk@use{words}}
\newcommand\tk@people{}\newcommand\tk@panel{}
% \supervisor{Role}{Name}{ID number, may be empty}, repeat as needed
\newcommand\supervisor[3]{\gappto\tk@people{\tk@person{#1}{#2}{#3}}}
\newcommand\examiner[3]{\gappto\tk@panel{\tk@person{#1}{#2}{#3}}}

% ---------------------------------------------------------------- front-matter pages
\newcommand\tk@heading[1]{%
  {\centering\large\bfseries\iftk@id\MakeUppercase{#1}\else#1\fi\par}\vspace{1.2em}}
% \begin{frontpage}{Title} : any extra page, listed in the contents
\newenvironment{frontpage}[1]{\clearpage\phantomsection
  \addcontentsline{toc}{\tk@fronttoc}{\iftk@id\texorpdfstring{\MakeUppercase{#1}}{#1}\else#1\fi}%
  \tk@heading{#1}}{\clearpage}
\newcommand\tk@fronttoc{chapter}
\newenvironment{dedication}{\clearpage\thispagestyle{plain}\null\vfill
  \begin{center}\itshape}{\end{center}\vfill\vfill\clearpage}
\newenvironment{abstract*}{}{}
\renewenvironment{abstract}{%
  \begin{frontpage}{\iftk@id Abstrak\else Abstract\fi}%
  \iftk@id\begin{singlespace}\tk@abshead{title}\fi\noindent\ignorespaces}{%
  \par\tk@ifset{keywords}{\medskip\noindent
    \textbf{\iftk@id Kata kunci\else Keywords\fi:} \tk@use{keywords}\par}%
  \iftk@id\end{singlespace}\fi\end{frontpage}}
% Indonesian theses: the English abstract
\newenvironment{abstractEN}{%
  \begin{frontpage}{Abstract}\begin{otherlanguage}{english}\begin{singlespace}%
  \tk@abshead{titleEN}\noindent\ignorespaces}{%
  \par\tk@ifset{keywordsEN}{\medskip\noindent\textbf{Keywords:} \tk@use{keywordsEN}\par}%
  \end{singlespace}\end{otherlanguage}\end{frontpage}}
\newcommand\tk@abshead[1]{{\centering\bfseries\tk@use{#1}\par\medskip
  \normalfont\tk@use{author}\par\tk@ifset{sid}{NIM \tk@use{sid}\par}}\vspace{1em}}
\newcommand\tk@ackname{Acknowledgements}
\tk@ifregion{us}{\renewcommand\tk@ackname{Acknowledgments}}{}
\iftk@id\renewcommand\tk@ackname{Kata Pengantar}\fi
\newenvironment{acknowledgements}{%
  \begingroup\edef\x{\endgroup\noexpand\begin{frontpage}{\tk@ackname}}\x}{\end{frontpage}}

% ---- title pages
\newcommand\maketitlepage{%
  \begin{titlepage}\hypersetup{pageanchor=false}\singlespacing\centering
  \tk@ifregion{us}{\tk@titleUS}{\iftk@id\tk@titleID\else\tk@titleUK\fi}%
  \end{titlepage}\hypersetup{pageanchor=true}}
\newcommand\tk@titleUK{%
  \tk@ifset{logo}{\tk@use{logo}\par}\vspace*{\stretch{1}}
  {\LARGE\bfseries\tk@use{title}\par}\vspace{\stretch{1}}
  {\Large\tk@use{author}\par}
  \tk@ifset{sid}{\medskip Student number: \tk@use{sid}\par}\vspace{\stretch{1}}
  \tk@ifregion{au}
    {A thesis submitted in fulfilment of the requirements\\for the degree of}
    {A thesis submitted for the degree of}\par\medskip
  {\large\bfseries\tk@use{degree}\par}\vspace{\stretch{1}}
  \tk@ifset{department}{\tk@use{department}\par}
  \tk@ifset{faculty}{\tk@use{faculty}\par}
  {\large\tk@use{university}\par}\bigskip
  \tk@use{date}\par
  \tk@ifset{notice}{\vspace{\stretch{1}}{\small\tk@use{notice}\par}}}
\newcommand\tk@titleUS{%
  \vspace*{0.6in}{\large\bfseries\MakeUppercase{\tk@use{title}}\par}\vspace{\stretch{1}}
  by\par\medskip{\large\tk@use{author}\par}\vspace{\stretch{1}}
  A dissertation submitted in partial fulfillment\\of the requirements for the degree of\par\medskip
  \tk@use{degree}\par\medskip
  \tk@ifset{department}{(\tk@use{department})\par}\medskip
  at\par\medskip{\MakeUppercase{\tk@use{university}}\par}\medskip
  \tk@use{year}\par\vspace{\stretch{1}}
  \begin{flushleft}Doctoral Committee:\par\medskip
    \def\tk@person##1##2##3{\hspace*{2em}##2, ##1\par}\tk@people\tk@panel
  \end{flushleft}}
\newcommand\tk@levelname{\ifdefstring{\tk@level}{skripsi}{SKRIPSI}{%
  \ifdefstring{\tk@level}{tesis}{TESIS}{DISERTASI}}}
\newcommand\tk@titleID{%
  {\large\bfseries\MakeUppercase{\tk@use{title}}\par}\vspace{\stretch{1}}
  {\large\bfseries\tk@levelname\par}\medskip
  Diajukan sebagai salah satu syarat untuk memperoleh gelar\\ \tk@use{degree}\par
  \vspace{\stretch{1}}\tk@ifset{logo}{\tk@use{logo}\par\vspace{\stretch{1}}}
  Oleh:\par\medskip{\bfseries\tk@use{author}\\NIM \tk@use{sid}\par}\vspace{\stretch{1}}
  {\large\bfseries\MakeUppercase{\tk@use{department}}\\
   \MakeUppercase{\tk@use{faculty}}\\\MakeUppercase{\tk@use{university}}\\
   \MakeUppercase{\tk@use{city}}\\\tk@use{year}\par}}

% ---- US copyright page
\newcommand\makecopyrightpage{\clearpage\thispagestyle{empty}\null\vfill
  \begin{center}\copyright\ \tk@use{year} \tk@use{author}\\
  \iftk@id Hak cipta dilindungi undang-undang\else All rights reserved\fi\end{center}\vfill\clearpage}

% ---- signature blocks
\newcommand\signature[3]{% role, name, id
  \begin{minipage}[t]{0.46\linewidth}\centering #1\\[4.2em]
    \underline{#2}\\ \if\relax\detokenize{#3}\relax\else NIP/NIDN #3\fi\end{minipage}}
\newcommand\makeapproval{% Indonesian Halaman Pengesahan
  \begin{frontpage}{Halaman Pengesahan}\begin{singlespace}
  {\centering\bfseries\MakeUppercase{\tk@use{title}}\par}\bigskip
  \noindent\begin{tabular}{@{}l@{\ :\ }l@{}}Nama&\tk@use{author}\\NIM&\tk@use{sid}\\
    Program Studi&\tk@use{department}\end{tabular}\par\bigskip
  \noindent Telah disetujui oleh:\par\medskip
  \begingroup\def\tk@person{\tk@sign}\tk@signcount=0\noindent\tk@people\par\endgroup
  \bigskip\noindent
  \ifx\tk@panel\@empty\else Telah dipertahankan di depan Dewan Penguji pada
    tanggal \tk@use{defence}:\par\medskip
    \begingroup\def\tk@person{\tk@sign}\tk@signcount=0\noindent\tk@panel\par\endgroup\fi
  \end{singlespace}\end{frontpage}}
\newcount\tk@signcount
\newcommand\tk@sign[3]{\signature{#1}{#2}{#3}%
  \advance\tk@signcount by 1 \ifodd\tk@signcount\hfill\else\par\bigskip\noindent\fi}
\newcommand\signhere{\par\vspace{2em}\noindent\hfill\begin{minipage}{0.5\linewidth}\raggedright
  \iftk@id\tk@use{city}, \tk@use{date}\\[4em]\tk@use{author}\\NIM \tk@use{sid}
  \else\rule{\linewidth}{0.4pt}\\\tk@use{author}\\\tk@use{date}\fi\end{minipage}\par}

% ---- lists
\newcommand\makelists{%
  \begingroup\singlespacing
  \clearpage\phantomsection\pdfbookmark[0]{\contentsname}{toc}\tableofcontents
  \clearpage\phantomsection\addcontentsline{toc}{chapter}{\tk@caps\listfigurename}\listoffigures
  \clearpage\phantomsection\addcontentsline{toc}{chapter}{\tk@caps\listtablename}\listoftables
  \clearpage\endgroup}
\newcommand\tk@caps[1]{\iftk@id\texorpdfstring{\MakeUppercase{#1}}{#1}\else#1\fi}

% ---------------------------------------------------------------- bibliography
\RequirePackage[autostyle=true]{csquotes}
\iftk@id\DeclareQuoteAlias{american}{bahasai}\DeclareQuoteAlias{american}{indonesian}\fi
\RequirePackage[backend=biber,style=\tk@cite,natbib=true,maxcitenames=2,mincitenames=1,
  maxbibnames=99,giveninits=true,uniquename=false,uniquelist=false,isbn=false,
  autolang=none]{biblatex}
\ifdefstring{\tk@cite}{authoryear}{\DeclareNameAlias{sortname}{family-given}%
  \renewcommand*\nameyeardelim{\addcomma\space}}{}
\setlength\bibitemsep{0.6em}
\AtBeginBibliography{\singlespacing}
\iftk@id
  \DeclareLanguageMapping{bahasai}{english}
  \DefineBibliographyStrings{bahasai}{and={dan},andothers={dkk\adddot},in={dalam},
    pages={hlm\adddot},page={hlm\adddot},urlseen={diakses pada},phdthesis={Disertasi doktor},
    mathesis={Tesis magister},editor={ed\adddot},editors={ed\adddot},edition={ed\adddot},
    volume={vol\adddot},techreport={laporan teknis},nodate={t.t\adddot},
    january={Januari},february={Februari},march={Maret},april={April},may={Mei},june={Juni},
    july={Juli},august={Agustus},september={September},october={Oktober},november={November},
    december={Desember}}
\fi
\newcommand\makebibliography{\clearpage\phantomsection
  \printbibliography[heading=bibintoc,
    title={\iftk@id DAFTAR PUSTAKA\else References\fi}]}

% ---------------------------------------------------------------- links and cross-references
\RequirePackage[hidelinks,bookmarksnumbered,pdfusetitle=false]{hyperref}
\RequirePackage[nameinlink]{cleveref}
\iftk@id
  \crefname{figure}{Gambar}{Gambar}\crefname{table}{Tabel}{Tabel}
  \crefname{equation}{Persamaan}{Persamaan}\crefname{chapter}{Bab}{Bab}
  \crefname{section}{Subbab}{Subbab}\crefname{subsection}{Subbab}{Subbab}
  \crefname{appendix}{Lampiran}{Lampiran}
  \newcommand\crefpairconjunction{ dan }\newcommand\crefmiddleconjunction{, }
  \newcommand\creflastconjunction{, dan }\newcommand\crefrangeconjunction{ sampai }
  \addto\captionsbahasai{\renewcommand\contentsname{DAFTAR ISI}%
    \renewcommand\listfigurename{DAFTAR GAMBAR}\renewcommand\listtablename{DAFTAR TABEL}%
    \renewcommand\figurename{Gambar}\renewcommand\tablename{Tabel}}
  \newtheorem{theorem}{Teorema}[section]\newtheorem{definition}{Definisi}[section]
\else
  \crefname{figure}{Figure}{Figures}\crefname{table}{Table}{Tables}
  \crefname{equation}{Equation}{Equations}\crefname{chapter}{Chapter}{Chapters}
  \crefname{section}{Section}{Sections}\crefname{appendix}{Appendix}{Appendices}
  \newtheorem{theorem}{Theorem}[section]\newtheorem{definition}{Definition}[section]
\fi
\iftk@blue\hypersetup{colorlinks=true,allcolors=blue!70!black}\fi
\AtBeginDocument{\hypersetup{pdftitle={\tk@use{title}},pdfauthor={\tk@use{author}}}}

% ---------------------------------------------------------------- writing aids
% \todo{...} prints in red and is reported by "thesis.py check"
\newcommand\todo[1]{\textcolor{red}{[TODO: #1]}}
\endinput
