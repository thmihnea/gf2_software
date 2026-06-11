# Logic Simulator

<p align="center">
  <img src="assets/2d.png" width="49%" alt="2D view" /> <img src="assets/3d.png" width="49%" alt="3D view" />
</p>

The repository of Team 11 for the GF2 Software project, involving the design of a logic description language, and the implementation of a software logic simulator.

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
