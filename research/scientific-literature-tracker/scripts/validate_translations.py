#!/usr/bin/env python3
"""
Translation validation script for scientific literature reports.
Checks that Chinese abstracts are at least 25% the length of English abstracts.
Run after generating report data but before writing final Markdown.

Usage:
    python3 scripts/validate_translations.py /tmp/struct_bio_papers.json
"""

import json
import sys
import argparse


def validate_translations(data_path, min_ratio=0.25):
    """Validate Chinese translations against English originals.
    
    Returns:
        tuple: (complete_count, incomplete_count, incomplete_papers)
    """
    with open(data_path, 'r') as f:
        data = json.load(f)
    
    papers = data.get('pubmed', [])
    complete = []
    incomplete = []
    
    for paper in papers:
        en = paper.get('abstract', '')
        cn = paper.get('abstract_cn', '')
        
        if not en:
            continue
            
        ratio = len(cn) / len(en) if en else 0
        
        entry = {
            'pmid': paper.get('pmid'),
            'title': paper.get('title', '')[:50],
            'en_len': len(en),
            'cn_len': len(cn),
            'ratio': ratio,
            'status': '✅' if ratio >= min_ratio else '⚠️'
        }
        
        if ratio >= min_ratio:
            complete.append(entry)
        else:
            incomplete.append(entry)
    
    # Sort incomplete by ratio descending
    incomplete.sort(key=lambda x: x['ratio'], reverse=True)
    
    return len(complete), len(incomplete), incomplete


def main():
    parser = argparse.ArgumentParser(description='Validate Chinese translations')
    parser.add_argument('data_file', help='JSON file with pubmed papers')
    parser.add_argument('--min-ratio', type=float, default=0.25, 
                        help='Minimum Chinese/English length ratio (default: 0.25)')
    args = parser.parse_args()
    
    try:
        complete, incomplete, items = validate_translations(args.data_file, args.min_ratio)
        total = complete + incomplete
        
        print(f"=== Translation Validation Report ===")
        print(f"Total papers: {total}")
        print(f"✅ Complete (≥{args.min_ratio:.0%}): {complete}")
        print(f"⚠️  Incomplete (<{args.min_ratio:.0%}): {incomplete}")
        print()
        
        if incomplete:
            print(f"=== Incomplete Translations ({len(incomplete)}) ===")
            for item in items[:10]:
                print(f"  PMID {item['pmid']}: {item['ratio']:.0%} ({item['cn_len']}/{item['en_len']}) - {item['title']}")
            if len(items) > 10:
                print(f"  ... and {len(items) - 10} more")
        
        # Exit code: 0 if all complete, 1 if some incomplete
        sys.exit(0 if incomplete == 0 else 1)
        
    except FileNotFoundError:
        print(f"ERROR: File not found: {args.data_file}")
        sys.exit(2)
    except json.JSONDecodeError as e:
        print(f"ERROR: Invalid JSON: {e}")
        sys.exit(2)


if __name__ == '__main__':
    main()
