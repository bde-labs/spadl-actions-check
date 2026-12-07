import sys
from typing import List

from .checks import NOTE, evaluate
from .model import InputError, load
from .rules import MAX_BYTES

USAGE = "error: expected ACTIONS_CSV"


def read(path: str) -> bytes:
    try:
        with open(path, "rb") as fh:
            data: bytes = fh.read(MAX_BYTES + 1)
    except OSError:
        raise InputError("cannot read file")
    return data


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] == "" or argv[0].startswith("--"):
        sys.stderr.write(USAGE + chr(10))
        return 2
    path = argv[0]
    try:
        header, entries = load(read(path))
    except InputError as exc:
        sys.stderr.write("error: %s: %s" % (path, exc) + chr(10))
        return 2
    found = evaluate(header, entries)
    lines = [("header: %s: %s" % (rule, text)) if n == 0 else ("row %d: %s: %s" % (n, rule, text)) for n, rule, text in found]
    lines.append("problems: %d" % len(found) if found else "no spadl problems")
    lines.append(NOTE)
    sys.stdout.write("".join(x + chr(10) for x in lines))
    return 1 if found else 0
