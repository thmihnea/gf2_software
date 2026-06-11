# Packaging

This project can be bundled into a single standalone executable with [PyInstaller](https://pyinstaller.org/), allowing our users to run the logic simulator without Python, wxPython, or OpenGL libraries.

```bash
./logsim circuit.txt     # Launch with GUI
./logsim -c circuit.txt  # Launch with CLI
./logsim -h              # CLI Help Menu
```

## Build

```bash
./build.sh
```

The binary is written to `dist/logsim`. `build.sh` creates and uses the virtual environment `.venv`, installs the build dependencies, and runs PyInstaller against `logsim.spec` (at project root), the PyInstaller build config.

`logsim.spec` bundles the `src/locales/*.json` resources, and collects the lazily-imported PyOpenGL and wxPython compiled extensions. `resource_path()` in `src/util.py` resolves the bundled JSON files and unpacks them, which `errors.py` and `gui/gui_mmessages.py` then read from.

To build manually:

```bash
source .venv/bin/activate

pip install pyinstaller
python -m PyInstaller --noconfirm --clean logsim.spec
```

**Warning**: 

1. Output binary file is typically ~100MB in size, hence may be undesirable.
2. The binary built on one architecture (e.g., Linux x86_64) only supports that arch.


