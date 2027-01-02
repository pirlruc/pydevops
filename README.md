# DevOps Quality-as-a-Service

[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Reusable GitHub Actions quality gates for Python projects.

The workflows use uv, Ruff, Pylint, Mypy, coverage, an SBOM, and SAST. DAST is optional.

## Documentation

- **[Which workflow is for apps vs this repo](./.github/workflows/README.md)** (short index)
- **[Workflows (inputs, secrets, permissions, Dependabot)](./docs/workflows.md)**
- **[ci-python on Docker Hub](./docs/docker-hub.md)**
- **[ci-python on GitHub Packages](./docs/github-packages.md)**

## Example app integration

See **[`examples/call-python-quality.yml`](./examples/call-python-quality.yml)** and
[`examples/README.md`](./examples/README.md).

## Versioning

Pin callers to SemVer tags. Pass `devops_repository` and `devops_ref` and keep them
equal to that `uses:` pin.

```yaml
jobs:
  quality:
    permissions:
      actions: read
      packages: read
      contents: read
      pull-requests: write
    uses: pirlruc/pydevops/.github/workflows/python-quality.yml@5.0.1
    with:
      devops_repository: pirlruc/pydevops
      devops_ref: 5.0.1
      strictness_level: High
      docstring_format: Google
      enable_dast: false
    secrets:
      caller_pat: ${{ secrets.caller_pat }}
```

Cutting a release: land `main`, create an annotated tag (`git tag -a 3.3.0 -m "Release 3.3.0"`),
and publish a GitHub Release. Prefer tags without a `v` prefix to match existing `1.0.0` / `2.0.0`.
PyPI publish stays `workflow_dispatch`. The `ci-python` image is published to Docker Hub and GHCR.
Pin it by digest. The pull command and the tag table are in the image docs linked above.

## Repository layout

| Path                                       | Purpose                                                                           |
| ------------------------------------------ | --------------------------------------------------------------------------------- |
| `.github/workflows/README.md`              | **App vs DevOps** workflow index                                                  |
| `.github/workflows/python-quality.yml`     | **Apps:** `workflow_call` multi-job quality pipeline + optional tag release asset |
| `.github/workflows/python-codeql.yml`      | **Apps:** CodeQL analysis for Python |
| `.github/workflows/python-release.yml`     | **Apps:** sdist, wheel, CycloneDX, attestation, GitHub Release. No PyPI publish |
| `.github/workflows/python-package.yml`     | **Apps:** build and check a wheel and sdist, upload one artifact. The PyPI upload stays in the caller |
| `.github/workflows/python-scripts.yml`     | **Script repos:** ruff, mypy, docstrings, dead code, bandit, and coverage and complexity per module |
| `.github/workflows/publish-pypi.yml`       | **This repo:** manual PyPI (`workflow_dispatch`, `environment: pypi`)             |
| `.github/workflows/devops-ci.yml`          | **This repo:** consolidated CI (lint, Scorecard, dependency review, scripts jobs) |
| `.github/workflows/devops-scheduled.yml`   | **This repo:** Thursday lint/Scorecard/Mutmut/EOL |
| `docs/`                                    | Workflows, image docs, issues, deviations |
| `docker/ci-python/`                        | Published `ci-python` image |
| `.github/dependabot.yml`                   | uv, pip/npm under `dependencies/`, GitHub Actions                                 |
| `.github/dependencies/`                    | Pinned tools, `uv-version.txt`, jscpd npm package                                 |
| `.github/config/`                          | zizmor, Semgrep rules, `python-support-versions.json`                             |
| `.github/actions/install-uv`               | Composite: uv CLI from `uv-version.txt`                                           |
| `.github/actions/setup-uv-python`          | Composite: uv + `uv python install` (callers from `.devops`)                      |
| `.github/actions/qa-*`                     | Composites: secrets/SAST, app+Ruff, phased `ci_run_quality.sh`                    |
| `.github/config/semgrep/python-custom.yml` | Custom Semgrep rules                                                              |
| `scripts/`                                 | Metrics, gates, CI bundle shell script                                            |
| `examples/`                                | Minimal caller workflow samples                                                   |

## Local tooling (uv)

```bash
cd /path/to/devops-repo
uv sync
uv run python -m scripts.quality_gates
```

Set `QUALITY_OUTPUT_DIR` to your artifact directory when running gates locally.

## PyPI publishing

Configure [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) for this repository on
PyPI, create a **`pypi`**
[environment](https://docs.github.com/en/actions/deployment/targeting-different-environments/using-environments-for-deployment)
with any required approvals, then run **Publish to PyPI** via **`workflow_dispatch`**.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
