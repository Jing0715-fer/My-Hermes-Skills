# 2026-06-16 Session Lessons

Session: daily structural-biology literature cron run, 15 papers (Cryo-EM/X-ray/NMR/AlphaFold).

## Pitfall 1 — `urllib.request.urlopen` SSL EOF is silent in cron mode

**Symptom**: A batched fetch script using `urllib.request.urlopen(req, timeout=30)` failed on all 7 batches with:

```
urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1006)
```

The same URLs succeed fine via `wget`. The error happens **before any data is read**, so there is no partial body to retry on.

**Why**: Likely a TLS fingerprint/ALPN mismatch between the system Python's OpenSSL and NCBI's edge. The Cron shell environment has no `~/.curlrc`, no extra CA bundle, and Python's ssl module sometimes fails on certain `urllib.request` headers even when curl/wget are fine.

**Fix** — replace `urllib.request.urlopen` with `wget` for HTTP fetch in cron:

```bash
# ❌ Unreliable in cron — silently fails mid-batch with SSL EOF
python3 /tmp/fetch.py   # uses urllib.request.urlopen

# ✅ Works — wget is allowed by the security scanner and uses libcurl under the hood
wget -q -O /tmp/efetch_0.xml "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=..."
```

If you do need to parse XML/JSON in Python, the recommended pattern is:
1. `wget -q -O /tmp/file.xml URL`  (HTTP fetch)
2. `write_file` then `terminal python3 /tmp/parse.py`  (Python processing — script reads `/tmp/file.xml`)

**Update to skill**: `references/hermes-curl-pipe-security.md` lists "Python urllib (preferred for API calls)" as a workaround. **This is wrong for cron mode** — urllib is unreliable here. wget is the only reliable HTTP-fetch primitive in cron.

## Pitfall 2 — `write_file` raw JSON breaks if any string contains `"` (full-width or smart quote)

**Symptom**: `write_file(path='/tmp/cn_translations.json', content='{"42288482": "He said \"hello\"..."}')` fails with `JSONDecodeError: Expecting ',' delimiter`.

**Why**: Chinese translations frequently contain `"..."` (full-width quotes for quotation in scientific writing) and sometimes smart quotes `"..."`. When you build the JSON by hand in a Python string, you have to escape every `"` as `\"` — easy to miss. The JSON parser sees the unescaped quote and fails.

**Fix** — build the dict in Python and `json.dump` it:

```python
# Write a small builder script
import json
translations = {
    "42288482": "...含「分而治之」策略...",  # use 「」 in CN, no escape needed
    "42289949": "...",
}
with open('/tmp/cn_translations.json', 'w') as f:
    json.dump(translations, f, indent=2, ensure_ascii=False)
```

Then run `python3 /tmp/cn_dict.py` to actually write the file. Even better: when writing Chinese that contains quotation, use Chinese-style 「」 brackets instead of `"` — these don't need escaping and read more naturally in Chinese.

## Pitfall 3 — Tirith blocks `cat | python3` too, not just `curl | python3`

**Symptom**: `terminal` rejected `cat /tmp/file.json | python3 -c "import json; print(json.load(sys.stdin))"` with:

```
Security scan — [HIGH] Pipe to interpreter: cat | python3: Command pipes output from 'cat' directly to interpreter 'python3'.
```

**Why**: Tirith flags any `<download_or_cat> | <interpreter>` pattern, not just `curl`. The fix is the same as the curl case: read the file directly in Python, no pipe.

```python
# ✅ Works
import json
data = json.load(open('/tmp/file.json'))
```

**Update to skill**: `references/hermes-curl-pipe-security.md` only mentions `curl | python3`. The `cat | python3` variant is also blocked.

## Pitfall 4 — Path B high-IF journal search returned only 22 results (not 48)

**Symptom**: On 2026-06-16 the Path B esearch returned `count=22, fetched=22`, far fewer than the "~48" the skill body claims for a 3-day window. Overlap with Path A was only 11 PMIDs.

**Why**: PubMed index date rolls forward over time, and on any given day the absolute number of new papers in top-tier journals using structural methods varies. The "~48" figure is from a single test in 2026-06-12; treat it as an upper bound, not an expectation.

**No fix needed** — just don't panic if Path B returns <30 results on some days. The path is still worth running for cross-disciplinary SB papers that Path A misses (this run: eLife 42295992, mBio 42294672, JCI 42294902, Nature Comm 42288482 — all caught by Path B, all missed by Path A MeSH terms alone).

## Pitfall 5 — Method classification by keyword underweights multi-method papers

**Symptom**: Auto-classifier marked PMID 42288482 (KatG single-atom substitution) as "Cryo-EM" only, even though the paper uses X-ray crystallography, MS, UV-Vis, and EPR. The cryo-EM keyword appeared first in the abstract and dominated.

**Why**: The classifier checks for method keywords in priority order and stops at the first hit. Real papers use 2-4 methods; picking one and dropping the rest loses information.

**Fix (optional improvement)** — keep the multi-method representation: join all matched methods with `/`, but ALSO add a `primary_method` field for sorting. Currently the `/`-joined string works fine for display, but the curator may want a single canonical method for downstream stats.

No code change needed for this session; just be aware that "Cryo-EM/X-ray/MD" in the method column means primary-method-was-cryo-EM-but-also-uses-X-ray-and-MD.

## Useful Patterns Confirmed This Session

- **Batched wget + Python parsing split**: write 7 batch files via separate `wget -q -O` calls, then a single `python3 /tmp/parse_all.py` that opens each `/tmp/efetch_N.xml` in turn. Fast and reliable.
- **`sqlite3 -separator` for fast row inspection**: `sqlite3 /path/db "SELECT ... ORDER BY ..."` works without python wrapper. Use this for verification rather than parsing JSON.
- **Date filter `pubMonth` write as English abbr** (`Jun`), not numeric (`06`). This is enforced by the existing insert script and matches the DB convention.

## Tool-Call Budget Note

This session used ~25 tool calls and finished comfortably. Breakdown:
- Step 1 (fetch + parse): ~10 calls
- Step 4 (filter + curate): ~5 calls
- Step 5 (translation): ~3 calls
- Step 6 (report write): 1 call (write_file)
- Step 7 (DB write): 3 calls (build script + execute + verify)
- Step 9 (master index): 2 calls

The "skip Step 8 if budget tight" guidance from the skill body is correct in principle, but for a 15-paper run you have plenty of budget. The danger zone is when Path A returns 500+ candidates and the curator needs to read each abstract individually.
