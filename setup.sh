#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="gf2_software"
MINICONDA_PREFIX="${HOME}/miniconda3"

# ── Install conda if missing ──────────────────────────────────────────────────
if ! command -v conda &>/dev/null; then
    echo "conda not found — installing Miniconda..."

    OS="$(uname -s)"
    ARCH="$(uname -m)"

    if [ "${OS}" = "Linux" ]; then
        URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh"
    elif [ "${ARCH}" = "arm64" ] || [ "${ARCH}" = "aarch64" ]; then
        URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-arm64.sh"
    else
        URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.sh"
    fi

    INSTALLER="$(mktemp /tmp/miniconda.XXXXXX.sh)"
    curl -fsSL "${URL}" -o "${INSTALLER}"
    bash "${INSTALLER}" -b -p "${MINICONDA_PREFIX}"
    rm -f "${INSTALLER}"

    source "${MINICONDA_PREFIX}/etc/profile.d/conda.sh"
    conda config --set auto_activate_base false
    conda init bash
    echo "Miniconda installed and added to PATH."
    echo "NOTE: Open a new terminal after this script finishes for conda to be available."
else
    eval "$(conda shell.bash hook)"
fi

# ── Create or update the environment ─────────────────────────────────────────
if conda env list | grep -qE "^${ENV_NAME}[[:space:]]"; then
    echo "Updating existing '${ENV_NAME}' environment..."
    conda env update -n "${ENV_NAME}" -f environment.yml --prune
else
    echo "Creating '${ENV_NAME}' environment..."
    conda env create -f environment.yml
fi

# ── Install pre-commit hooks via the new environment's Python ─────────────────
conda run -n "${ENV_NAME}" pre-commit install

echo ""
echo "Setup complete."
echo "Run 'conda activate ${ENV_NAME}' to enter the environment."
