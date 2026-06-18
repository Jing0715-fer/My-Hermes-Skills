---
name: jsx-multi-edit
description: Safe multi-step file patching in Hermes sandbox — write to /tmp first, execute with terminal. Prevents state-loss bugs in execute_code.
---

# Multi-Step JSX/File Patching in Hermes Sandbox

## Problem
Complex multi-step file modifications fail in Hermes sandbox because `execute_code` state doesn't persist between calls. Variables reset, `new_content` becomes undefined mid-script.

## Pattern
**Write script to /tmp first → execute with terminal**

```bash
# Step 1: Write the modification script to /tmp
write_file path: /tmp/fix.py
content:
#!/usr/bin/env python3
with open('/path/to/file.tsx', 'r') as f:
    lines = f.readlines()
# ... all modifications in one script ...
with open('/path/to/file.tsx', 'w') as f:
    f.write(new_content)
print("Done!")

# Step 2: Execute it
terminal command: python3 /tmp/fix.py
```

## Key Learnings (Trial & Error)

1. **Never assume state persists** — if a script has 3+ steps, write the ENTIRE script to /tmp before executing
2. **Empty file disaster** — `open(path, 'w')` with no content wipes the file if something fails mid-script. Always write to /tmp first
3. **verify with grep/count after** — check `wc -l` and key markers to confirm file integrity
4. **git checkout as safety net** — always recoverable with `git checkout path`
5. **For JSX/template changes**: Complex multi-section replacements in JSX can be tricky — consider writing the entire new file section as one template string rather than many small patches

## When to Use
- Complex file modifications with 3+ steps
- Replacing large blocks of JSX/HTML
- Any modification where partial failure would corrupt the file
- When you need to re-read the file in every call anyway

## Safety Checklist
- [ ] Write complete script to /tmp first
- [ ] Verify target file exists and has expected content
- [ ] Run `wc -l` after write to confirm line count
- [ ] Run `npm run build` (for frontend) to verify compilation
- [ ] Git checkout if anything looks wrong
