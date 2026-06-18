#!/usr/bin/env python3
"""
TypeScript validation helper for multi-file recovery / refactor work.

Usage:
  python3 ts-validate.py [--baseline]

If --baseline is passed, captures the current error count as the expected baseline
(only errors in src/ are counted; node_modules noise is filtered).

Otherwise, runs tsc and reports only NEW errors in src/ compared to baseline.

Designed for workflows where:
- You're patching 10+ files in sequence
- Each patch should be validated before moving to the next
- node_modules is noisy with pre-existing framework type errors
- LSP diagnostic line numbers can be stale
"""

import subprocess
import sys
import re
import os
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(os.environ.get("PROJECT_ROOT", "."))
BASELINE_FILE = PROJECT_ROOT / "/tmp/ts-error-baseline.txt"


def get_src_errors() -> tuple[int, str]:
    """Run tsc and return (count, filtered_output) for src/ errors only."""
    try:
        result = subprocess.run(
            ["npx", "tsc", "--noEmit", "--skipLibCheck"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=180,
        )
    except subprocess.TimeoutExpired:
        return -1, "tsc timed out after 180s"

    output = result.stdout + result.stderr
    # Filter to src/ errors only
    src_lines = [
        line for line in output.splitlines()
        if line.strip()
        and "node_modules" not in line
        and not line.startswith(">")
    ]
    return len(src_lines), "\n".join(src_lines)


def save_baseline() -> None:
    """Capture current src/ error count as baseline."""
    count, output = get_src_errors()
    BASELINE_FILE.write_text(f"{count}\n{output}\n---\n")
    print(f"[BASELINE] {count} src/ errors captured to {BASELINE_FILE}")


def compare_to_baseline() -> int:
    """Compare current src/ errors against baseline. Print diff. Returns exit code."""
    if not BASELINE_FILE.exists():
        print("[ERROR] No baseline. Run with --baseline first.", file=sys.stderr)
        return 2

    baseline_count = int(BASELINE_FILE.read_text().splitlines()[0])
    current_count, current_output = get_src_errors()
    delta = current_count - baseline_count

    timestamp = datetime.now().strftime("%H:%M:%S")

    if delta == 0:
        print(f"[{timestamp}] ✓ No new errors ({current_count} src/ errors, same as baseline)")
        return 0
    elif delta > 0:
        print(f"[{timestamp}] ✗ {delta} NEW ERRORS ({current_count} vs baseline {baseline_count}):")
        # Show first 20 new errors
        baseline_lines = set(BASELINE_FILE.read_text().splitlines())
        new_errors = [
            line for line in current_output.splitlines()
            if line and line not in baseline_lines
        ]
        for line in new_errors[:20]:
            print(f"  {line}")
        if len(new_errors) > 20:
            print(f"  ... and {len(new_errors) - 20} more")
        return 1
    else:
        # delta < 0: improved! rare but possible
        print(f"[{timestamp}] ✓ {abs(delta)} FEWER errors ({current_count} vs baseline {baseline_count})")
        return 0


if __name__ == "__main__":
    if "--baseline" in sys.argv:
        save_baseline()
    else:
        sys.exit(compare_to_baseline())
