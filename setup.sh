#!/usr/bin/env bash
set -e

ENV_NAME="gf2_software"

if ! command -v conda &>/dev/null; then
    echo "Error: conda is not installed. Please install Miniconda or Anaconda first."
    echo "https://docs.conda.io/en/latest/miniconda.html"
    exit 1
fi

if conda env list | grep -q "^${ENV_NAME} "; then
    echo "Environment '${ENV_NAME}' already exists. Updating..."
    conda env update -f environment.yml --prune
else
    echo "Creating environment '${ENV_NAME}'..."
    conda env create -f environment.yml
fi

eval "$(conda shell.bash hook)"
conda activate "${ENV_NAME}"

echo "Installing pre-commit hooks..."
pre-commit install

echo ""
echo "Setup complete. To activate the environment, run:"
echo "    conda activate ${ENV_NAME}"
