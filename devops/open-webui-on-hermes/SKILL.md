---
name: open-webui-on-hermes
category: devops
description: Install and run open-webui on macOS alongside hermes-agent (avoids FFmpeg compilation, langchain conflicts, and anaconda permission issues)
---

# open-webui on hermes-agent

Install and run open-webui as a user tool alongside hermes-agent.

## The Problem

- hermes-agent's venv (`~/.hermes/hermes-agent/venv/`) has langchain dependency conflicts with open-webui
- anaconda base (`/opt/anaconda3/`) has pip permission issues
- conda ffmpeg deps env fails due to libmamba solver
- `brew install ffmpeg` times out at cmake step

## Solution: uv venv + constraint file + port 8080

```bash
# 1. FFmpeg: use imageio-ffmpeg's bundled binary (avoids all install pain)
pip install "imageio[ffmpeg]"
FFMPEG=$(python3 -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())")
ln -sf "$FFMPEG" ~/bin/ffmpeg

# 2. open-webui: uv venv with av constraint to avoid PyAV compilation
uv venv ~/.venvs/open-webui --python 3.11
source ~/.venvs/open-webui/bin/activate
uv pip install open-webui --constraint <(echo "av==14.0.1")

# 3. Run on port 8080 (5000 is taken by macOS AirPlay Receiver)
# --host 0.0.0.0 makes it accessible on LAN too
open-webui serve --port 8080 --host 0.0.0.0
```

## Key discoveries

| Item | Finding |
|------|---------|
| Default port | **5000** (occupied by macOS AirPlay Receiver) |
| Solution | Use `--port 8080` |
| Access URL | `http://localhost:8080` |
| FFmpeg binary | via `imageio-ffmpeg` package, NOT brew/conda |

## Related references

- `references/libreoffice-poppler-macos13.md` — LibreOffice and poppler installation findings for macOS 13 arm64, including the pptx-glimpse Node.js fallback for PPTX preview rendering without external dependencies.

## Verification

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:5000
# 403 = running and needs login (expected)
# 000 = not running
```

## Startup

```bash
source ~/.venvs/open-webui/bin/activate && open-webui serve
```

## Ollama as open-webui LLM backend

Hermes Agent cannot serve as open-webui's LLM backend (no /v1/chat/completions API).
Use Ollama for local LLM inference instead:

```bash
# Install Ollama
brew install ollama  # or download from ollama.ai

# Pull a model (llama3 is good starter)
ollama pull llama3

# Start Ollama (runs on port 11434)
ollama serve

# In open-webui: Settings → Admin Panel → Models → Add Ollama
# URL: http://localhost:11434
```

Hermes then manages Ollama: model selection, prompt templates, task automation.
