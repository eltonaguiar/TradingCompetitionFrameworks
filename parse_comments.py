#!/usr/bin/env python3
"""Parse discussion comments from gh output."""

import json
import sys

def parse_comments(discussion_num):
    import subprocess
    result = subprocess.run(
        ["gh", "discussion", "view", str(discussion_num), "--json", "comments"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return
    data = json.loads(result.stdout)
    comments = data.get("comments", {}).get("nodes", [])
    print(f"Discussion #{discussion_num}: {len(comments)} comments")
    print("=" * 60)
    for i, c in enumerate(comments):
        body = c.get("body", "")
        author = c.get("author", {}).get("login", "unknown")
        print(f"--- Comment {i+1} by {author} ---")
        print(body[:1000])
        print()

if __name__ == "__main__":
    num = int(sys.argv[1]) if len(sys.argv) > 1 else 278
    parse_comments(num)
