# Flat-script fixture

A caller of `python-scripts.yml`: `scripts/*.py` with tests beside them, the tool
configuration in `pyproject.toml`, and the hash-locked tools in `tools.txt`. The caller
harness copies it twice; the `low` copy gets an untested module and fails the coverage floor.
