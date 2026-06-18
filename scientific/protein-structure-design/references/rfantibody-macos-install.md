# RFantibody macOS Installation Reference

## Problem

The original `pyproject.toml` references CUDA-specific packages that don't exist on macOS:
- `cuda-python==11.8` — no macOS wheel
- `dgl` with cu118 wheel URL — no macOS wheel
- PyTorch from `https://download.pytorch.org/whl/cu118` — CUDA-only

## Solution

Create a macOS-compatible `pyproject.toml`:

```toml
[project]
name = "rfantibody"
version = "1.0.0"
requires-python = "==3.10.*"
dependencies = [
    "torch>=2.3,<2.7",
    "torchaudio>=2.3,<2.7",
    "torchvision>=0.18,<0.22",
    "torch-utils",
    "numpy>=1.0,<2.0",
    "hydra-core",
    "icecream",
    "opt-einsum",
    "biotite>=0.38.0",
    "e3nn",
    "pyrsistent",
    "click>=8.0.0",
    "pandas",
]

[tool.uv]
required-environments = ["sys_platform == 'darwin' and platform_machine == 'arm64'"]
```

Key changes from original:
1. Removed `cuda-python==11.8`
2. Removed `dgl` (CUDA-only wheel)
3. Changed torch deps from cu118 index to version ranges
4. Removed `[[tool.uv.index]]` pointing to cu118
5. Added `required-environments` to force macOS-compatible resolution

## Install Commands

```bash
cd ~/Projects/RFantibody

# Backup original
cp pyproject.toml pyproject.toml.bak

# Write macOS-compatible pyproject.toml (use content above)

# Sync with uv
uv sync
```

## Verification

```bash
cd ~/Projects/RFantibody
uv run python -c "import torch; print('torch:', torch.__version__); import rfantibody; print('rfantibody: OK')"
```
