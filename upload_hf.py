#!/usr/bin/env python3
"""Standalone script to upload hf_dataset/ to Hugging Face.

Usage:
    python upload_hf.py
"""

import os
import subprocess
import sys
from pathlib import Path

REPO_ID = "MohamedGomaa30/Synthetic-Egy-Speech-Dataset"
HF_DIR = Path("hf_dataset")


def main():
    if not HF_DIR.exists() or not (HF_DIR / "metadata.jsonl").exists():
        print("ERROR: hf_dataset/ not found — run the export stage first", file=sys.stderr)
        sys.exit(1)

    token = os.environ.get("HUGGINGFACE_TOKEN")
    if not token:
        from dotenv import load_dotenv
        load_dotenv()
        token = os.environ.get("HUGGINGFACE_TOKEN")
    if not token:
        print("ERROR: Set HUGGINGFACE_TOKEN env var or add it to .env", file=sys.stderr)
        sys.exit(1)

    try:
        subprocess.run(
            ["hf", "auth", "login", "--token", token],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as e:
        print(f"ERROR: HF login failed: {e.stderr}", file=sys.stderr)
        sys.exit(1)

    try:
        subprocess.run(
            ["hf", "upload", "--repo-type", "dataset", REPO_ID, ".",],
            check=True,
            capture_output=True,
            text=True,
            cwd=str(HF_DIR.resolve()),
        )
    except subprocess.CalledProcessError as e:
        print(f"ERROR: HF upload failed: {e.stderr}", file=sys.stderr)
        sys.exit(1)

    print(f"Uploaded {HF_DIR}/ to {REPO_ID}")


if __name__ == "__main__":
    main()
