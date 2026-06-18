#!/usr/bin/env python3
"""Translate papers to Chinese via MiniMax API. Checkpoint every paper.

WORKING CONFIGURATION (2026-06-03 verified):
- Endpoint: https://api.minimaxi.com/anthropic (no /v1)
- Use client.beta.messages.create() — standard endpoint returns ThinkingBlock only
- Short, direct prompt — verbose role-setting prompts cause ThinkingBlock mode
- max_tokens=4000 (enough for thinking ~500 tokens + text output)

This script is RESILIENT to timeout: the `if p.get('abstract_cn')` skip pattern
ensures already-translated papers are preserved on restart. Checkpoint save
after every paper.

Usage:
    # Start in background (recommended)
    terminal(background=true, command="python3 /tmp/translate_papers.py")

    # Monitor
    process(action='poll', session_id='proc_xxx', timeout=60)

    # Required environment variable: MINIMAX_API_KEY in ~/.hermes/.env
"""
import json
import anthropic
import time
import os
import sys

# ---- Configuration ----
DATA_FILE = '/tmp/curated_papers.json'  # input/output (papers keyed by PMID)

# Load API key from .env
env_vars = {}
with open('/Users/lijing/.hermes/.env') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            env_vars[k] = v

api_key = env_vars.get('MINIMAX_API_KEY')
if not api_key:
    sys.exit("MINIMAX_API_KEY not found in /Users/lijing/.hermes/.env")

# Setup client
client = anthropic.Anthropic(
    api_key=api_key,
    base_url="https://api.minimaxi.com/anthropic"  # NO /v1 suffix — 404 with /v1
)

# ---- Translation function ----

def translate(abstract_en):
    """Translate English abstract to Chinese via MiniMax beta endpoint."""
    if not abstract_en or len(abstract_en.strip()) < 50:
        return None
    try:
        # Short, direct prompt — verbose prompts cause ThinkingBlock + garbage
        text_input = abstract_en[:2000]
        response = client.beta.messages.create(
            model="MiniMax-M2.7",
            max_tokens=4000,
            system="You are a professional scientific translator. Translate English abstracts to Chinese accurately. Output ONLY Chinese translation.",
            messages=[{"role": "user", "content": [{"type": "text", "text": f"请翻译为中文，仅输出译文：\n\n{text_input}"}]}]
        )
        # Iterate blocks and pick the text type (skip ThinkingBlock)
        for block in response.content:
            if block.type == "text":
                cn = block.text.strip()
                # Clean common garbage prefixes
                if '中文摘要：' in cn:
                    cn = cn.split('中文摘要：', 1)[1].strip()
                if '翻译：' in cn:
                    cn = cn.split('翻译：', 1)[1].strip()
                if cn.startswith('标题：'):
                    # Strip prefix line
                    parts = cn.split('\n\n', 1)
                    cn = parts[1].strip() if len(parts) > 1 else cn
                return cn
        return None
    except Exception as e:
        print(f"  Translation error: {e}", file=sys.stderr)
        return None


# ---- Main loop ----

if __name__ == '__main__':
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        papers = json.load(f)

    print(f"Loaded {len(papers)} papers to translate")

    translated_count = 0
    for pmid, p in papers.items():
        # Skip if already translated (RESILIENT TO TIMEOUT)
        if p.get('abstract_cn') and len(p['abstract_cn']) > 100:
            print(f"  PMID {pmid}: already translated ({len(p['abstract_cn'])} chars), skip")
            continue
        en_abs = p.get('abstract', '')
        print(f"  PMID {pmid}: translating ({len(en_abs)} chars EN)...", end=" ", flush=True)
        cn = translate(en_abs)
        if cn:
            ratio = len(cn) / max(len(en_abs), 1)
            p['abstract_cn'] = cn
            translated_count += 1
            print(f"OK ({len(cn)} chars CN, ratio {ratio:.0%})")
        else:
            print("FAILED")
        # Checkpoint save — preserve progress on timeout
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(papers, f, indent=2, ensure_ascii=False)
        time.sleep(0.5)  # rate limit

    print(f"\n✅ Translation complete: {translated_count} newly translated")
