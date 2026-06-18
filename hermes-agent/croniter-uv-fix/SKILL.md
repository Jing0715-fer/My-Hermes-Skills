---
name: croniter-uv-fix
description: Fix croniter unavailable in Hermes cron jobs by copying to UV Python environment
---
# Fix: croniter unavailable in Hermes cron jobs

## Problem
Hermes gateway uses UV-managed Python, which has its own isolated site-packages.
Croniter is installed in the venv but NOT in the UV Python environment.
Result: `0 9 * * *` style cron expressions fail; only `every Xh`/`every Xm` work.

## Solution
Manually copy croniter + dependencies from venv to UV Python site-packages:

```bash
SRC="/Users/lijing/.hermes/hermes-agent/venv/lib/python3.11/site-packages"
DST="$HOME/.local/share/uv/python/cpython-3.11.15-macos-aarch64-none/lib/python3.11/site-packages"

# Copy croniter and its dependencies
cp -r "$SRC/croniter" "$DST/" 2>/dev/null
cp -r "$SRC/dateutil" "$DST/" 2>/dev/null
cp -r "$SRC/six.py" "$DST/" 2>/dev/null
cp -r "$SRC/pytzdata" "$DST/" 2>/dev/null  # dateutil dependency
```

## Verification
```bash
$UV_PYTHON/bin/python3.11 -c "from croniter import croniter; print('OK')"
```

## Notes
- UV Python path may change with different uv versions; find it via:
  `ps aux | grep gateway` → look for `uv run` or direct python path
- After copying, restart gateway: `pkill -f gateway` or `hermes gateway restart`
