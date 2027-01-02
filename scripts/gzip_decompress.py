"""Stand in for ``gzip -d`` when an image has no gzip and the job is not root.

GNU tar ``-z`` runs ``gzip -d`` with the archive on stdin. setup-uv unpacks uv that
way. This stand-in does that one thing and refuses every other use.
"""

from __future__ import annotations

import gzip
import re
import shutil
import sys
import zlib

# One flag per argument: --decompress, --uncompress, or short flags of d and c with a d.
_DECOMPRESS_FLAG = re.compile(r'--decompress|--uncompress|-c*d[cd]*')


def _is_decompress(args: list[str]) -> bool:
    return bool(args) and all(_DECOMPRESS_FLAG.fullmatch(arg) for arg in args)


def main(argv: list[str]) -> int:
    """Decompress stdin to stdout; return 2 for any other use, 1 for bad data."""
    if not _is_decompress(argv):
        sys.stderr.write('gzip stand-in: only decompresses stdin (gzip -d)\n')
        return 2
    try:
        with gzip.GzipFile(fileobj=sys.stdin.buffer) as src:
            shutil.copyfileobj(src, sys.stdout.buffer)
    except (OSError, EOFError, zlib.error) as err:
        sys.stderr.write(f'gzip stand-in: {err}\n')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
