# -*- mode: python ; coding: utf-8 -*-
"""Build the stand-alone program:

    python -m PyInstaller --noconfirm packaging/gear-design.spec

The result is the folder ``dist/GearDesign``: ``GearDesign.exe`` and every
library, plugin and data file that it needs. The drawing needs the fonts of
the system it runs on.
"""

import sys
from pathlib import Path

# PyInstaller imports the hooks of every package that is installed next to the
# program; on a full distribution such as Anaconda that nests deeper than the
# default limit allows.
sys.setrecursionlimit(max(sys.getrecursionlimit(), 5000))

root = Path(SPECPATH).parent


def _qt_runtime_binaries() -> list[tuple[str, str]]:
    """Bundle the Qt binding DLLs that conda keeps outside the packages.

    On a conda install ``pyside6`` and ``shiboken6`` ship their runtime DLLs
    in ``Library/bin`` instead of the package directories, where PyInstaller
    does not look for them.  Without these two files the frozen program stops
    with ``DLL load failed while importing Shiboken``.
    """
    if sys.platform != "win32":
        return []
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    bin_dir = Path(sys.prefix) / "Library" / "bin"
    names = (f"pyside6.{tag}-win_amd64.dll", f"shiboken6.{tag}-win_amd64.dll")
    return [(str(bin_dir / name), ".") for name in names if (bin_dir / name).is_file()]


analysis = Analysis(
    [str(root / "src" / "main.py")],
    pathex=[str(root)],
    binaries=_qt_runtime_binaries(),
    datas=[],
    # The canvas imports this backend by name; PyInstaller looks for such
    # imports itself, this entry makes sure it is kept.
    hiddenimports=["matplotlib.backends.backend_qtagg"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Only PySide6 is used: the other bindings stay out. The notebook and
    # data-science packages are left out as well; a full distribution such as
    # Anaconda has them and PyInstaller would follow every optional import of
    # Matplotlib into them, which makes the folder several times larger.
    excludes=[
        "PyQt5",
        "PyQt6",
        "PySide2",
        "tkinter",
        "IPython",
        "ipykernel",
        "ipywidgets",
        "jupyter",
        "notebook",
        "dask",
        "distributed",
        "xarray",
        "pandas",
        "scipy",
        "statsmodels",
        "numba",
        "networkx",
        "sympy",
        "sphinx",
        "docutils",
        "pytest",
    ],
    noarchive=False,
)
python_archive = PYZ(analysis.pure)

exe = EXE(
    python_archive,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="GearDesign",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # the program is a window; errors are shown in a message box
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

collect = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="GearDesign",
)
