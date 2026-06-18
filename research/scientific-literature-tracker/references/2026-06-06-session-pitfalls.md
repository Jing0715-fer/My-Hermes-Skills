# 2026-06-06 Session Pitfalls

## Python Variable Name Corruption (IMPORTANT)

**Symptom**: Variable names in Python scripts written via `write_file` tool or `cat > file << 'PYEOF'` heredoc are silently corrupted. `STRUCT_KW` becomes `STR_KW`, etc.

**Root cause**: The write_file tool and heredoc occasionally truncate parts of compound underscore variable names.

**Workaround**: Use shortest possible variable names (2-4 chars):
```python
# Safe
SKW = ['crystal structure', 'cryo-em', ...]
EKW = ['photosynthesis', 'gwas', ...]

# Corrupts
STRUCT_KW = [...]        # becomes STR_KW
EXCLUDE_KEYWORDS = [...] # becomes EXC_KEYWORDS
```

**Detection**: `NameError: name 'STR_KW' is not defined. Did you mean: 'STRUCT_KW'?` — classic symptom. Rewrite with short names immediately.

## generate_daily_reports.py Date Format Mismatch

**Symptom**: Script prints "✅ 2026 06 05/: 7篇" but no folder is created.

**Root cause**: Script uses raw `pub_date` as folder name. `"2026 06 05"` (space) creates folder with spaces, not `"2026-06-05"` (hyphen).

**Fix**: Normalize ALL pub_date values to `YYYY-MM-DD` before calling the script:
```python
import json, re
with open('/tmp/struct_bio_papers.json', 'r') as f:
    data = json.load(f)
for pmid, p in data.items():
    pd = p.get('pub_date', '')
    m = re.match(r'(\d{4})\s+(\d{1,2})\s+(\d{1,2})', pd)
    if m:
        p['pub_date'] = f"{m.group(1)}-{m.group(2).zfill(2)}-{m.group(3).zfill(2)}"
    # Also handle "2026 Jun 05" format
    months = {'Jan':'01','Feb':'02','Mar':'03','Apr':'04','May':'05','Jun':'06',
              'Jul':'07','Aug':'08','Sep':'09','Oct':'10','Nov':'11','Dec':'12'}
    for mon, num in months.items():
        if mon in pd:
            m2 = re.search(rf'(\d{{4}})\s+{mon}\s+(\d{{1,2}})', pd)
            if m2:
                p['pub_date'] = f"{m2.group(1)}-{num}-{m2.group(2).zfill(2)}"
with open('/tmp/struct_bio_papers.json', 'w') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
```

## MiniMax API Persistent Quota Exhaustion — Error 2056

**Symptom**: All translation requests return `429 usage limit exceeded (2056)`. Waiting and retrying does NOT fix it.

**Root cause**: Plan-level quota depleted (not transient rate limit).

**Workaround**: 
1. Skip translations, use English-only abstracts
2. Add report note about API quota exhaustion
3. If error 2056 on first 2-3 attempts, skip ALL remaining translations immediately

## cat heredoc Also Corrupts Variables

Same variable name corruption as write_file. Use very short variable names in heredoc scripts too.
