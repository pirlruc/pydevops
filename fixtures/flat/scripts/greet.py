"""Print a greeting."""

import sys


def greet(name: str) -> str:
    """Return a greeting for one name.

    Args:
        name: Who to greet. Blank means everyone.

    Returns:
        The greeting.
    """
    if not name.strip():
        return "Hello, everyone"
    return f"Hello, {name.strip()}"


def main(argv: list[str]) -> int:
    """Print a greeting for the names given.

    Args:
        argv: Names, without the program name.

    Returns:
        The exit code.
    """
    print(greet(" ".join(argv)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
