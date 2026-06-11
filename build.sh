#!/usr/bin/env bash
#
# Build a standalone, single-file `logsim` executable with PyInstaller.
#
# Output: dist/logsim
#     ./dist/logsim circuit.txt
#     ./dist/logsim -c circuit.txt
#     ./dist/logsim -h
#
# WARNING: The build is OS/arch specific.

set -euo pipefail
cd "$(dirname "$0")"

VENV=.venv
PY="$VENV/bin/python"

# 1. Virtual environment.
#    wxPython / PyOpenGL are reused from the system site-packages (no Linux pip
#    wheel for wxPython), so the venv is created with --system-site-packages.
if [ ! -x "$PY" ]; then
    echo ">> Creating $VENV (with access to system site-packages for wxPython)"
    python3 -m venv --system-site-packages "$VENV"
fi

# 2. Build/runtime dependencies.
echo ">> Installing build dependencies into $VENV"
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet pyinstaller ply pillow
#    The Fedora system numpy links FlexiBLAS, which aborts at runtime when
#    frozen (its BLAS backend/config are not in the bundle). Install the pip
#    numpy wheel (it bundles OpenBLAS) into the venv so it shadows the system
#    copy and the resulting binary is self-contained.
"$PY" -m pip install --quiet --ignore-installed --no-deps numpy

# 3. Build.
echo ">> Building dist/logsim"
"$PY" -m PyInstaller --noconfirm --clean logsim.spec

echo ">> Done. Binary at: $(pwd)/dist/logsim"
