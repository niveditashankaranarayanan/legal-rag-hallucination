"""Freeze PREREGISTRATION.md in one step, without opening it in an editor.

It removes the editing notes ("How to use this file" and any "Decide" notes),
changes the status line to FROZEN, fills in today's date, and prints the
file's SHA-256 so you can quote it later. Run it only after you have read
every section and kept only the hypotheses you actually expect.

Usage:
    python scripts/freeze_prereg.py
Then commit:
    git add -A && git commit -m "Freeze preregistration and benchmark questions"
"""

import hashlib
import re
import sys
from datetime import date
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "PREREGISTRATION.md"
NOTE_START = re.compile(r">\s*\*\*(How to use this file|Decide)")


def freeze(text, today):
    if re.search(r"(?im)^status:\s*frozen\b", text):
        raise SystemExit("PREREGISTRATION.md is already frozen. Any change now goes "
                         "in the deviations log at the bottom.")
    kept, in_note = [], False
    for line in text.split("\n"):
        if NOTE_START.match(line):
            in_note = True
            continue
        if in_note and line.startswith(">"):
            continue
        in_note = False
        kept.append(line)
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(kept))
    text, n_status = re.subn(r"(?m)^Status:[ \t]*DRAFT[ \t]*$", "Status: FROZEN", text)
    text, n_date = re.subn(r"(?m)^Date frozen:.*$", f"Date frozen: {today.isoformat()}", text)
    if not (n_status and n_date):
        raise SystemExit("Couldn't find the 'Status: DRAFT' and 'Date frozen:' lines. "
                         "Nothing was changed.")
    return text


def main():
    text = PATH.read_text(encoding="utf-8")
    print("Before freezing, make sure that:\n"
          "  - you have read section 2 (hypotheses) and kept only predictions you expect\n"
          "  - the 30 questions in data/benchmark/questions.csv are checked\n")
    if input("Type yes to freeze: ").strip().lower() != "yes":
        sys.exit("Not frozen. Nothing was changed.")
    frozen = freeze(text, date.today())
    PATH.write_text(frozen, encoding="utf-8")
    digest = hashlib.sha256(PATH.read_bytes()).hexdigest()
    print(f"\nFrozen on {date.today().isoformat()}.\nSHA-256: {digest}\n"
          "Now commit it, before running step 4:\n"
          '  git add -A && git commit -m "Freeze preregistration and benchmark questions"')


if __name__ == "__main__":
    main()
