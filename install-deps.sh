#!/usr/bin/env bash
set -Eeuo pipefail
if [[ $(uname -s) != Linux ]]; then
    echo 'This installer requires Debian/Ubuntu Linux.' >&2
    exit 1
fi
packages=(texlive-xetex texlive-latex-extra texlive-science tex-gyre
          fonts-texgyre fonts-noto-cjk fontconfig poppler-utils
          python3 python3-sympy python3-coverage)
missing=()
for package in "${packages[@]}"; do
    if ! dpkg-query -W -f='${Status}' "$package" 2>/dev/null | grep -qx 'install ok installed'; then
        missing+=("$package")
    fi
done
if ((${#missing[@]})); then
    privilege=()
    if ((EUID != 0)); then privilege=(sudo); fi
    "${privilege[@]}" apt-get update
    "${privilege[@]}" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
    fc-cache -f
fi
for tool in xelatex kpsewhich pdftoppm pdfinfo python3 fc-match; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
python3 -c 'import sympy; print("sympy", sympy.__version__)'
for package in fontspec.sty amsmath.sty mhchem.sty tcolorbox.sty enumitem.sty longtable.sty tabularx.sty booktabs.sty titlesec.sty fancyhdr.sty geometry.sty; do
    [[ -n $(kpsewhich "$package") ]] || { echo "Missing TeX package: $package" >&2; exit 1; }
done
for family in 'Noto Serif CJK SC' 'TeX Gyre Termes'; do
    fc-match -f '%{family}\n' "$family" | grep -Fq "$family" || { echo "Missing font: $family" >&2; exit 1; }
done
echo 'PASS Linux dependencies'
