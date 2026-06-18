# LibreOffice / poppler installation findings (macOS 13)

## Environment
- macOS 13.0 arm64 (Darwin 22.1.0)
- Homebrew: Tier 3 support (unreliable)
- conda: /opt/anaconda3 (anaconda base)

## LibreOffice

### Latest stable (26.2.3) — incompatible
- URL: `https://download.documentfoundation.org/libreoffice/stable/26.2.3/mac/x86_64/LibreOffice_26.2.3_MacOS_x86-64.dmg`
- brew: checksum mismatch (Apple Silicon binary not provided for this version)
- Requires **macOS Big Sur (11)+**

### Old stable (7.4.8) — URL is 404
- Expected URL: `https://download.documentfoundation.org/libreoffice/stable/7.4.8/mac/x86_64/LibreOffice_7.4.8_MacOSX_x86-64.dmg`
- Archive URL (`/libreoffice/old/...`) also returns 404
- 7.4.x was the last series that officially supported macOS 10.14+

### Brew install — hangs indefinitely
- `brew install libreoffice --force-bottle` hangs at `curl` stage fetching the cask from GitHub raw
- Network to `raw.githubusercontent.com` may be blocked/throttled
- Workaround: download DMG manually from a mirror

### Fallback: pptx-glimpse (Node.js, no LibreOffice needed)
```bash
npm install pptx-glimpse
# Renders PPTX as SVG/PNG in Node.js, no LibreOffice/poppler needed
```

## poppler (pdftoppm)

### brew install — times out / hangs
- Same network issue as LibreOffice
- `brew install poppler --force-bottle` times out at JSON API fetch

### conda — platform incompatible
```bash
conda install -c conda-forge poppler  # fails: osx-arm64 not available
```

### System tools (none available on macOS 13)
- `pstopdf` exists at `/usr/bin/pstopdf` (PostScript → PDF only, not PDF → images)
- `gs` (Ghostscript) — not installed
- `mutool` (MuPDF) — not installed

## Already available (conda)
- `python-pptx` — `/opt/anaconda3/bin/python3 -c "import pptx"`
- `pymupdf` — `/opt/anaconda3/bin/python3 -c "import fitz"`
- `pdf2image` — `/opt/anaconda3/bin/python3 -c "import pdf2image"`
- `Pillow` — `/opt/anaconda3/bin/python3 -c "from PIL import Image"`

These are installed but **cannot generate preview images without a PDF-to-image tool** (LibreOffice or pdftoppm).

## Preview generation chain
```
PPTX → LibreOffice (headless) → PDF → pdftoppm → JPEG/PNG → Base64 → browser
```
Any break in this chain causes fallback failure.

## Recommendations for macOS 13
1. **Best**: Use `pptx-glimpse` (Node.js, no external deps) — modify `route.ts` to call it instead
2. **Good**: Manually download LibreOffice 7.4.x DMG from a mirror if available
3. **Last resort**: VPN/proxy to speed up brew download