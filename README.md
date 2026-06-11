<h1 align="center">Logic Simulator</h1>

<p align="center">
  <em>Team 11 project for GF2: Software, Part IIA Engineering Tripos</em><br />
  A software logic simulator for our own logic description language.
</p>

<p align="center">
  <a href="https://github.com/thmihnea/gf2_software/actions/workflows/tests.yml">
    <img src="https://img.shields.io/badge/TESTS-PASSING-brightgreen?style=for-the-badge" />
  </a>
  &nbsp;&nbsp;
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/license-MIT-blue.svg?style=for-the-badge" alt="License: MIT" />
  </a>
  &nbsp;&nbsp;
  <img src="https://img.shields.io/badge/python-3.14-blue.svg?style=for-the-badge" alt="Python 3.14" />
</p>

<p align="center">
  <img src="assets/2d.png" width="49%" alt="2D view" />
  <img src="assets/3d.png" width="49%" alt="3D view" />
</p>

## Running

First set up the development environment by running `./setup.sh`. The script automatically installs Miniconda if `conda` is not already on your PATH (Linux and macOS only), then creates a conda environment called `gf2_software` from `environment.yml` (or updates it if it already exists) and installs the project's pre-commit hooks. It is safe to re-run at any time to pick up dependency changes. If Miniconda was freshly installed, open a new terminal afterwards so that the `conda` command is available.

Once setup is complete, activate the environment and run logsim from source:

```bash
./setup.sh
conda activate gf2_software

python src/logsim.py circuit.txt     # Launch with GUI
python src/logsim.py -c circuit.txt  # Launch with CLI
```

## Standalone executable

Build a single standalone binary executable with `./build.sh`. Afterwards, just run the output at `dist/logsim` with: `./logsim circuit.txt`.

See [docs/packaging.md](docs/packaging.md) for details and caveats.
