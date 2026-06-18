---
name: large-file-js-string-patching
description: Safely patch Python files containing large inline JS/HTML strings without rewriting the whole file. Use Python execute_code with targeted str.replace instead of write_file or patch when shell escaping breaks.
triggers:
  - Python file with embedded JavaScript strings causing shell escaping failures
  - patch tool reports "old_string not found" on a file you can clearly see the text in
  - attempting to write_file a 1000+ line Python file that contains complex JS/HTML
---

# Large Embedded-JS File Patching

## Context
When a Python file contains very long inline JavaScript strings (hundreds of lines, many nested quotes), attempting to rewrite the entire file using `write_file` often fails silently or corrupts the JS strings due to shell/JSON escaping issues. Rewriting also loses git history and makes review impossible.

## Pattern
Instead of rewriting the whole file, use **Python `execute_code` with targeted string replacements**:

```python
replacements = [
    ("OLD_STRING_EXACT_1", "NEW_STRING_1"),
    ("OLD_STRING_EXACT_2", "NEW_STRING_2"),
]
for old, new in replacements:
    if old in content:
        content = content.replace(old, new, 1)
        print(f"✓ Replaced: {old[:60]}...")
    else:
        print(f"✗ NOT FOUND: {old[:60]}...")
with open("/path/to/file.py", "w") as f:
    f.write(content)
```

## Key principles
- Find the **smallest unique substring** for each replacement — enough context to be unique but not so large that it fails to match
- Use `replace(old, new, 1)` to replace only the first occurrence when the same pattern appears multiple times
- Always verify with `ast.parse()` after patching:
  ```python
  import ast
  ast.parse(open("/path/to/file.py").read())  # raises SyntaxError if broken
  ```
- Check remaining references with `grep -n "OLD_VAR"` to confirm all occurrences were fixed

## Workflow
1. `git show HEAD:path > /tmp/original.py` — backup original
2. Identify all unique substrings to replace
3. Batch all replacements in one `execute_code` script
4. Verify with `ast.parse()` + `grep` for leftover references
5. If a patch fails ("not found"), use `execute_code` to read lines around the expected location and adjust the match string

## When to use this over `patch`
- File is > 500 lines with complex nested quoting → use `execute_code` with `str.replace`
- File has embedded code (JS, SQL, HTML) with quotes that conflict with shell escaping → use `execute_code`
- When `patch` reports "old_string not found" despite the string appearing correct → the issue is likely encoding/escaping in the tool layer, not the file content; use `execute_code` instead
