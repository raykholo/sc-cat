#!/usr/bin/env python3
"""Check tracked UTF-8 text for possible missing serial commas.

Usage: python3 scripts/oxford-check.py [<base-ref>]
Without a base, check the whole repository; with one, check added/changed lines.
Allow entries are path<TAB>exact matched text<TAB>reason. Review false positives
and quotations before allowing them. Binary files are skipped.
"""
import re
import subprocess
import sys
from pathlib import Path

PAT = re.compile(r"\b[\w'-]+, [\w' -]{1,40}? (and|or) [\w'-]+")
ROOT = Path(__file__).resolve().parent.parent


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args])


def main():
    if len(sys.argv) > 2:
        sys.exit(__doc__)
    allowed = set()
    for line in (ROOT / 'scripts/oxford-allow.txt').read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        path, match, reason = line.split('\t', 2)
        if not reason.strip():
            sys.exit('Every allow entry needs a reason')
        allowed.add((path, match))
    changed = None
    if len(sys.argv) == 2:
        changed = {}
        diff = git('diff', '--no-ext-diff', '--unified=0', sys.argv[1], '--').decode()
        path = None
        for line in diff.splitlines():
            if line.startswith('+++ b/'):
                path = line[6:]
            elif line.startswith('@@'):
                hunk = re.search(r'\+(\d+)(?:,(\d+))? @@', line)
                start = int(hunk[1])
                count = int(hunk[2]) if hunk[2] is not None else 1
                changed.setdefault(path, set()).update(range(start, start + count))
    hits = 0
    for raw in git('ls-files', '--cached', '--others', '--exclude-standard', '-z').split(b'\0'):
        if not raw:
            continue
        path = raw.decode()
        if path.startswith('.lane/') or path == 'scripts/oxford-allow.txt':
            continue
        if changed is not None and path not in changed:
            continue
        try:
            data = (ROOT / path).read_bytes()
            if b'\0' in data:
                continue
            lines = data.decode('utf-8').splitlines()
        except (UnicodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            if changed is not None and number not in changed[path]:
                continue
            for match in PAT.finditer(line):
                if (path, match[0]) not in allowed:
                    print(f'{path}:{number}: {match[0]}')
                    hits += 1
    print(f'Oxford check: {hits} unreviewed matches')
    return bool(hits)


if __name__ == '__main__':
    sys.exit(main())
