# packaging/ — desktop build inputs

Everything needed to turn the repository into the two release binaries.
The build commands are in the main `README.md` ("Rebuilding the binaries");
this file explains what each piece is for.

| file | role |
| --- | --- |
| `desktop_main.py` | entry point of the frozen executable (`si-toolkit.exe`). Thin wrapper around `si_toolkit.app.serve` with two robustness additions: it tries a candidate list of ports (8765 first) instead of dying on "address already in use", and it pins matplotlib to the non-interactive Agg backend before anything imports it. `--no-browser` starts the server without opening a browser (used by the install-time smoke test). |
| `si_toolkit_desktop.spec` | PyInstaller freeze recipe. Bundles `src/si_toolkit` (code + `web/` assets + `data/` CSVs/JSON) into a one-directory distribution; scipy/numpy/matplotlib are pulled in as hidden imports, the `zoneinfo` timezone database is kept because scipy's tz support needs it. |
| `setup.iss` | Inno Setup script. Takes the frozen directory from `dist/si-toolkit/` and produces `dist/si-toolkit-1.0.0-setup.exe`: Program Files install, Start-menu + optional desktop shortcut, MIT licence page, "launch after install" checkbox, proper uninstaller. LZMA2/ultra64 compression (≈ 184 MB bundle → ≈ 58 MB installer). |
| `si_toolkit.ico` | application icon, generated from the manuscript's figure palette (`#1a1a2e` / `#f5b041`), multi-resolution 16–256 px. |

## Why a one-directory PyInstaller bundle (not one-file)

A single-file `.exe` unpacks its payload to a temp directory on every
launch (slow, and antivirus scanners dislike it). The one-directory layout
installs as-is, starts instantly, and is also perfectly usable as a
*portable* app — copy `dist/si-toolkit/` to a USB stick and run
`si-toolkit.exe` from there; the resource lookup (`src/si_toolkit/paths.py`)
resolves data and web assets relative to the frozen executable either way.

## Verified install path

The release installer was tested end to end on a clean machine profile:

1. `si-toolkit-1.0.0-setup.exe /VERYSILENT /DIR=...` → exit 0, exe present.
2. `si-toolkit.exe --no-browser` → `http://127.0.0.1:8765/api/library/summary`
   returns all 1426 curves (median 0.2098), `/api/audit` on a pasted
   six-point curve returns contraction 0.290469 (the analytic value).
3. Uninstaller (silent) → exit 0; install directory, desktop icon,
   Start-menu entry and the uninstall registry key are all gone.

## Platform note

PyInstaller is not cross-compiling: the frozen `.exe` must be built on
Windows (it was built and tested on 64-bit Windows 11, Python 3.13). The
wheel is pure Python and platform-independent. macOS/Linux users run
`pip install .` + `si-toolkit serve`, which is the same application.
