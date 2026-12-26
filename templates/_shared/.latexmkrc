# Used by VS Code (LaTeX Workshop) and by GitHub. The browser editor does not need it.
$out_dir = 'build';
$bibtex_use = 2;
$force_mode = 1;   # like Overleaf: finish the PDF even when there are errors
# \include{chapters/...} needs the same folders inside build/
use File::Path qw(make_path);
make_path(map { "build/$_" } grep { -d $_ && !/^build$/ } glob('* */*'));
