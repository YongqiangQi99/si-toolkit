# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for the si-toolkit desktop application.

Build (from the repository root, with the package's dependencies installed):

    pip install pyinstaller
    python -m PyInstaller --noconfirm --clean packaging/si_toolkit_desktop.spec

Output: ``dist/si-toolkit/si-toolkit.exe`` (one-dir bundle: the executable plus
the bundled Python runtime, numpy, scipy, matplotlib and the data tables).
The Inno Setup script in this directory turns that folder into ``Setup.exe``.

Notes on the frozen layout:

* the web assets and the data tables are *inside* the package
  (``si_toolkit/web``, ``si_toolkit/data``), and both are resolved at runtime
  through ``Path(__file__).parent`` -- which under PyInstaller points into the
  bundle. The ``datas`` entries below therefore have to land at exactly those
  package-relative destinations;
* matplotlib is pinned to Agg by the entry script (figures are rendered to
  PNG only), so every interactive backend and GUI toolkit is excluded to keep
  the bundle small.
"""
from pathlib import Path

# SPECPATH is the directory holding this spec file (Project/packaging), so the
# repository root is one level up.
ROOT = Path(SPECPATH).resolve().parent
SRC = ROOT / "src"

block_cipher = None

# Interactive GUI backends/toolkits are never used: the app renders figures
# with Agg and displays everything through the system browser.
EXCLUDES = [
    "tkinter",
    "PyQt5", "PyQt6", "PySide2", "PySide6",
    "wx",
    "gi",
    "matplotlib.backends.backend_gtk",
    "matplotlib.backends.backend_gtk3agg",
    "matplotlib.backends.backend_gtk3cairo",
    "matplotlib.backends.backend_gtk4",
    "matplotlib.backends.backend_gtk4agg",
    "matplotlib.backends.backend_gtk4cairo",
    "matplotlib.backends.backend_qt",
    "matplotlib.backends.backend_qt5",
    "matplotlib.backends.backend_qt5agg",
    "matplotlib.backends.backend_qtagg",
    "matplotlib.backends.backend_tkagg",
    "matplotlib.backends.backend_wx",
    "matplotlib.backends.backend_wxagg",
    "matplotlib.backends.backend_webagg",
    "matplotlib.backends.backend_webagg_core",
    "matplotlib.backends.backend_nbagg",
    # scipy >= 1.14 exposes optional "array API" backends (dask/cupy/jax/torch)
    # whose imports PyInstaller follows even though they sit in try/except;
    # the app uses only the numpy backend, so exclude them and their heavy
    # transitive dependencies (the whole PyData stack), keeping the bundle lean.
    "dask", "distributed",
    "cupy", "cupyx",
    "jax", "jaxlib", "flax",
    "torch",
    "pandas", "pyarrow", "fsspec", "zarr", "xarray",
    "seaborn", "statsmodels", "sklearn", "skimage",
    "networkx", "sympy", "numba", "llvmlite",
    "bokeh", "panel", "holoviews", "hvplot", "altair", "plotly", "datashader",
    "param", "pyviz_comms", "colorcet",
    "IPython", "ipykernel", "ipywidgets", "jupyter", "jupyter_core",
    "jupyter_client", "jupyterlab", "notebook", "nbconvert", "nbformat", "nbclient",
    "tables", "h5py", "mpi4py",
    # dev / docs / build tools pulled in transitively by numpy/scipy
    "pytest", "_pytest", "setuptools", "black", "mypy", "astroid", "pylint",
    "sphinx", "numpydoc", "sphinxcontrib",
    "conda", "ruamel", "aiohttp", "sqlalchemy", "zstandard",
    "werkzeug", "flask", "jinja2", "click", "prompt_toolkit", "jedi", "parso",
    "babel", "cryptography", "lief", "pydantic", "pydantic_core",
    "aiodns", "pycares", "yarl", "multidict", "frozenlist", "propcache",
    "aiohappyeyeballs", "aiobotocore", "botocore", "boto3", "s3fs",
]

a = Analysis(
    [str(ROOT / "packaging" / "desktop_main.py")],
    pathex=[str(SRC), str(ROOT / "packaging")],
    binaries=[],
    datas=[
        (str(SRC / "si_toolkit" / "web"), "si_toolkit/web"),
        (str(SRC / "si_toolkit" / "data"), "si_toolkit/data"),
    ],
    hiddenimports=[
        "si_toolkit",
        "si_toolkit.app",
        "si_toolkit.audit",
        "si_toolkit.cli",
        "si_toolkit.core",
        "si_toolkit.curves",
        "si_toolkit.io_utils",
        "si_toolkit.library",
        "si_toolkit.plotting",
        "si_toolkit.types",
        # rendering / numerics used at runtime
        "numpy",
        "scipy",
        "scipy.interpolate",
        "scipy.interpolate._rgi",
        "scipy.optimize",
        "scipy.optimize._brent",
        "matplotlib",
        "matplotlib.backends.backend_agg",
        "matplotlib.figure",
        "matplotlib.pyplot",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="si-toolkit",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,               # UPX corrupts some scientific DLLs; keep it off
    console=True,            # the console shows the URL and stops the server
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,               # no icon shipped yet; see packaging/README.md
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="si-toolkit",
)
