# -*- mode: python ; coding: utf-8 -*-

import os

from PyInstaller.utils.hooks import collect_submodules

project_root = os.path.abspath(SPECPATH)  # noqa: F821  (injected by PyInstaller)
src_dir = os.path.join(project_root, "src")

# PyOpenGL resolves its GL/platform bindings lazily through ctypes, so
# PyInstaller's static analysis cannot see them. Pull the packages in whole.
hidden_imports = collect_submodules("OpenGL") + collect_submodules("OpenGL_accelerate")

# wxPython's compiled extension modules (wx._core, wx._xml, wx._glcanvas, ...)
# are imported dynamically; the bundled hook misses some (e.g. wx._xml, pulled
# in by wx.richtext). Force-collect just the compiled extensions; the wx._*
# filter avoids dragging in optional/broken wx.lib.* submodules.
hidden_imports += [m for m in collect_submodules("wx") if m.startswith("wx._")]

a = Analysis(
    [os.path.join(src_dir, "logsim.py")],
    pathex=[src_dir],  # so flat imports (errors, util, gui, ...) resolve
    binaries=[],
    datas=[(os.path.join(src_dir, "locales"), "locales")],  # -> <bundle>/locales/
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "_pytest", "ruff"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="logsim",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # console=True keeps stdout/stderr for the CLI (-c) and help/error output.
    # On Windows this also shows a console window behind the GUI; build a
    # separate console=False variant there if a window-only GUI is wanted.
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
