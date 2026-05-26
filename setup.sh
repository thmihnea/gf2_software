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
        case "${ARCH}" in
            x86_64)          URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh" ;;
            aarch64|arm64)   URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-aarch64.sh" ;;
            ppc64le)         URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-ppc64le.sh" ;;
            s390x)           URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-s390x.sh" ;;
            *)               echo "Unsupported Linux architecture: ${ARCH}"; exit 1 ;;
        esac
    elif [ "${OS}" = "Darwin" ]; then
        case "${ARCH}" in
            arm64)           URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-arm64.sh" ;;
            x86_64)          URL="https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.sh" ;;
            *)               echo "Unsupported macOS architecture: ${ARCH}"; exit 1 ;;
        esac
    else
        echo "Unsupported OS: ${OS}. This script requires Linux or macOS."; exit 1
    fi

    INSTALLER="$(mktemp /tmp/miniconda.XXXXXX.sh)"
    curl -fsSL "${URL}" -o "${INSTALLER}"
    bash "${INSTALLER}" -b -p "${MINICONDA_PREFIX}"
    rm -f "${INSTALLER}"

    source "${MINICONDA_PREFIX}/etc/profile.d/conda.sh"
    conda config --set auto_activate_base false

    # Ensure conda is sourced in both ~/.bashrc (interactive shells) and
    # ~/.bash_profile (login shells on Linux, which may not source ~/.bashrc).
    conda init bash
    CONDA_INIT_LINE="source \"${MINICONDA_PREFIX}/etc/profile.d/conda.sh\""
    for RC in "${HOME}/.bash_profile" "${HOME}/.profile"; do
        if [ -f "${RC}" ] && ! grep -qF "conda.sh" "${RC}"; then
            echo "${CONDA_INIT_LINE}" >> "${RC}"
            echo "Added conda init to ${RC}"
        fi
    done

    echo "Miniconda installed. Open a new terminal for conda to be available."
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
