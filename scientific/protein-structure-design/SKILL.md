---
name: protein-structure-design
description: >
  Install and run protein structure design tools: RFdiffusion (de novo protein structure generation),
  ProteinMPNN (protein sequence design from structure), and RFantibody (antibody/nanobody design pipeline).
  These are PyTorch-based Rosetta Commons tools that require GPU for practical use.
  Trigger when: user mentions RFdiffusion, ProteinMPNN, RFantibody, protein design,
  binder design, antibody design, de novo protein, or wants to install/run these tools.
---

# Protein Structure Design Tools

## Overview

Three key tools from Rosetta Commons for computational protein design:

| Tool | Purpose | Repo |
|------|---------|------|
| **RFdiffusion** | De novo protein structure generation via diffusion | `RosettaCommons/RFdiffusion` |
| **ProteinMPNN** | Protein sequence design given a backbone structure | `dauparas/ProteinMPNN` |
| **RFantibody** | Antibody/nanobody design pipeline (uses RFdiffusion + ProteinMPNN + RF2) | `RosettaCommons/RFantibody` |

All three are **PyTorch-based** and require **NVIDIA GPU + CUDA** for practical inference.
On macOS (no NVIDIA GPU), they can run on CPU but will be extremely slow (hours vs minutes).

## Installation

### Prerequisites

```bash
# Check for GPU
nvidia-smi  # If this fails, you have no NVIDIA GPU

# On macOS without NVIDIA GPU, PyTorch will use CPU (or MPS if available)
python3 -c "import torch; print('CUDA:', torch.cuda.is_available()); print('MPS:', torch.backends.mps.is_available())"
```

### Environment Setup

**⚠️ IMPORTANT**: On the user's Mac (M1, conda 24.11.3), `conda run` hangs and conda environment
python executables timeout. Use `python3 -m venv` + pip instead:

```bash
# ✅ Correct approach (macOS)
python3 -m venv /opt/anaconda3/envs/<envname>
/opt/anaconda3/envs/<envname>/bin/pip install torch numpy

# ❌ Avoid (hangs on this machine)
conda create -n <envname> python=3.10
conda run -n <envname> pip install torch  # HANGS
```

### RFdiffusion

```bash
# 1. Clone
cd ~/Projects
git clone https://github.com/RosettaCommons/RFdiffusion.git

# 2. Create venv
python3 -m venv /opt/anaconda3/envs/rfdiffusion
/opt/anaconda3/envs/rfdiffusion/bin/pip install torch numpy

# 3. Install se3-transformer (NOT on PyPI, must install from git)
/opt/anaconda3/envs/rfdiffusion/bin/pip install git+https://github.com/FabianFuchsML/se3-transformer-public.git

# 4. Patch setup.py to remove se3-transformer from install_requires
#    (it's already installed above, and pip can't find it on PyPI)
#    Change: install_requires=['torch', 'se3-transformer']
#    To:     install_requires=['torch']

# 5. Install RFdiffusion in editable mode
cd ~/Projects/RFdiffusion
/opt/anaconda3/envs/rfdiffusion/bin/pip install -e .
```

**Key files:**
- `scripts/run_inference.py` — main inference script
- Model weights must be downloaded separately (see README)

### ProteinMPNN

```bash
# 1. Clone
cd ~/Projects
git clone https://github.com/dauparas/ProteinMPNN.git

# 2. Create venv
python3 -m venv /opt/anaconda3/envs/proteinmpnn
/opt/anaconda3/envs/proteinmpnn/bin/pip install torch numpy

# 3. No additional install needed (pure Python scripts)
```

**Key files:**
- `protein_mpnn_run.py` — main script
- `protein_mpnn_utils.py` — utilities
- Model weights in `vanilla_model_weights/`, `soluble_model_weights/`, `ca_model_weights/`

### RFantibody

```bash
# 1. Clone
cd ~/Projects
git clone https://github.com/RosettaCommons/RFantibody.git

# 2. Install uv if not present
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. Modify pyproject.toml for macOS compatibility:
#    - Remove "cuda-python==11.8" (no macOS wheel)
#    - Remove "dgl" with cu118 wheel URL (no macOS wheel)
#    - Change torch/torchaudio/torchvision to version ranges: ">=2.3,<2.7"
#    - Add [tool.uv] required-environments = ["sys_platform == 'darwin' and platform_machine == 'arm64'"]

# 4. Sync with uv
cd ~/Projects/RFantibody
uv sync
```

**pyproject.toml modifications for macOS:**
```toml
# Remove these lines:
# "cuda-python==11.8",
# "dgl",
# torch = { index = "pytorch" }
# torchaudio = { index = "pytorch" }
# torchvision = { index = "pytorch" }
# dgl = { url = "https://data.dgl.ai/wheels/torch-2.3/cu118/..." }
# [[tool.uv.index]] name = "pytorch" url = "https://download.pytorch.org/whl/cu118"

# Add version ranges instead:
# "torch>=2.3,<2.7",
# "torchaudio>=2.3,<2.7",
# "torchvision>=0.18,<0.22",

# Add at bottom:
# [tool.uv]
# required-environments = ["sys_platform == 'darwin' and platform_machine == 'arm64'"]
```

## Running Inference

### RFdiffusion

```bash
/opt/anaconda3/envs/rfdiffusion/bin/python scripts/run_inference.py \
  --config-name=inference \
  inference.output_prefix=output/rfdiffusion \
  inference.num_designs=1 \
  contigmap.contigs="[100-100]" \
  inference.write_trajectory=false
```

### ProteinMPNN

```bash
cd ~/Projects/ProteinMPNN
/opt/anaconda3/envs/proteinmpnn/bin/python protein_mpnn_run.py \
  --pdb_path input/structure.pdb \
  --out_folder output/ \
  --num_seq_per_target 1 \
  --sampling_temp 0.1 \
  --seed 42
```

### RFantibody

```bash
cd ~/Projects/RFantibody
uv run rfdiffusion --help
uv run proteinmpnn --help
uv run rf2 --help
```

## Common Pitfalls

### No NVIDIA GPU on macOS

All three tools are designed for GPU inference. On macOS:
- **CUDA**: Not available (no NVIDIA GPU)
- **MPS (Metal)**: PyTorch partially supports it, but these tools may not work correctly
- **CPU**: Works but extremely slow (10-100x slower than GPU)
- **Recommendation**: Use cloud GPU (Modal, Lambda Labs, etc.) for actual design work

### se3-transformer Not on PyPI

`se3-transformer` must be installed from git, not pip. If RFdiffusion's `setup.py` lists it as a dependency, pip will fail. Fix: install from git first, then patch setup.py to remove the dependency.

### RFantibody pyproject.toml

The original pyproject.toml references CUDA-specific packages and PyTorch wheels that don't exist on macOS. Must modify before `uv sync`.

### Model Weights

All three tools require pre-trained model weights that are NOT included in the repos:
- RFdiffusion: Download from Google Drive links in README
- ProteinMPNN: Included in repo (`*_model_weights/` directories)
- RFantibody: Uses RFdiffusion + ProteinMPNN weights

## GPU Cloud Options

For practical use, consider:
- **Modal** (`modal-serverless-gpu` skill) — serverless GPU, pay per use
- **Lambda Labs** — cheap GPU instances
- **RunPod** — community GPU cloud

See `modal-serverless-gpu` skill for deployment patterns.
