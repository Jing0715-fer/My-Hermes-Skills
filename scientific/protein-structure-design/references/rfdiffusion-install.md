# RFdiffusion Installation Reference

## macOS-Specific Notes

- `se3-transformer` is NOT on PyPI — must install from git
- After installing se3-transformer, patch `setup.py` to remove it from `install_requires`
- Model weights must be downloaded separately (Google Drive links in README)

## Verified Install Commands (2026-06-08)

```bash
# Clone
cd ~/Projects && git clone https://github.com/RosettaCommons/RFdiffusion.git

# Create venv (NOT conda — conda run hangs on this machine)
python3 -m venv /opt/anaconda3/envs/rfdiffusion

# Install PyTorch
/opt/anaconda3/envs/rfdiffusion/bin/pip install torch numpy

# Install se3-transformer from git
/opt/anaconda3/envs/rfdiffusion/bin/pip install git+https://github.com/FabianFuchsML/se3-transformer-public.git

# Patch setup.py: change install_requires=['torch', 'se3-transformer']
#                  to install_requires=['torch']
sed -i '' "s/install_requires=\['torch', 'se3-transformer'\]/install_requires=['torch']/" \
  ~/Projects/RFdiffusion/setup.py

# Install RFdiffusion
cd ~/Projects/RFdiffusion
/opt/anaconda3/envs/rfdiffusion/bin/pip install -e .
```

## Verification

```bash
/opt/anaconda3/envs/rfdiffusion/bin/python -c "
import torch
print('torch:', torch.__version__)
import equivariant_attention
print('se3-transformer: OK')
"
```
