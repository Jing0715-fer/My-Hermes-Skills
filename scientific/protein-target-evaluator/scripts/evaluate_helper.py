#!/usr/bin/env python3
"""Helper script for protein target evaluation."""

import sys
import subprocess
import json
from pathlib import Path

# Base directory
BASE_DIR = Path("/Users/lijing/Documents/my_note/LLM-Wiki")
DATA_DIR = BASE_DIR / "data"
WIKI_DIR = BASE_DIR / "wiki"
EVALUATIONS_DIR = WIKI_DIR / "evaluations"

API_BASE_URL = "http://localhost:5555"

def check_server():
    """Check if the evaluation server is running."""
    import urllib.request
    try:
        urllib.request.urlopen(f"{API_BASE_URL}/api/stats", timeout=5)
        return True
    except:
        return False

def evaluate_target(uniprot_id: str, force: bool = False):
    """Evaluate a protein target by UniProt ID."""
    import urllib.request
    
    url = f"{API_BASE_URL}/api/evaluate?uniprot_id={uniprot_id}"
    if force:
        url += "&force=true"
    
    try:
        with urllib.request.urlopen(url, timeout=120) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        return {"error": str(e)}

def list_evaluations():
    """List all evaluated targets."""
    import urllib.request
    
    try:
        with urllib.request.urlopen(f"{API_BASE_URL}/api/evaluations", timeout=10) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        return {"error": str(e)}

def get_evaluation(uniprot_id: str):
    """Get evaluation details for a specific target."""
    import urllib.request
    
    try:
        with urllib.request.urlopen(f"{API_BASE_URL}/api/evaluations/{uniprot_id}", timeout=10) as response:
            return json.loads(response.read().decode())
    except Exception as e:
        return {"error": str(e)}

def main():
    if len(sys.argv) < 2:
        print("Usage: python evaluate_helper.py <command> [args]")
        print("\nCommands:")
        print("  check              - Check if server is running")
        print("  evaluate <uniprot> - Evaluate a target")
        print("  list               - List all evaluations")
        print("  get <uniprot>      - Get evaluation details")
        print("\nExamples:")
        print("  python evaluate_helper.py evaluate P00533")
        print("  python evaluate_helper.py get P04637")
        sys.exit(1)
    
    command = sys.argv[1]
    
    if command == "check":
        if check_server():
            print("✓ Server is running")
        else:
            print("✗ Server is not running")
            print(f"Start with: cd {DATA_DIR} && python pdb_web_ui.py")
    
    elif command == "evaluate":
        if len(sys.argv) < 3:
            print("Usage: evaluate <uniprot_id>")
            sys.exit(1)
        
        uniprot_id = sys.argv[2]
        print(f"Evaluating {uniprot_id}...")
        result = evaluate_target(uniprot_id)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    elif command == "list":
        result = list_evaluations()
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    elif command == "get":
        if len(sys.argv) < 3:
            print("Usage: get <uniprot_id>")
            sys.exit(1)
        
        uniprot_id = sys.argv[2]
        result = get_evaluation(uniprot_id)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)

if __name__ == "__main__":
    main()
