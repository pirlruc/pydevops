# Changelog

All notable changes to this repository are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [5.0.1] - 2027-01-02

### Changed

- `python-quality.yml`, `scripts/check-consumer-quality.sh` and the image docs pin ci-python 5.0.0: Debian index `sha256:4037d6f5…`, linux/amd64 `sha256:72bb9fa4…`; Alpine index `sha256:a6e1cc23…`, linux/amd64 `sha256:a0d5454f…`. The image ships gzip, so the job containers no longer need the gzip stand-in.

## [5.0.0] - 2027-01-02

### Added

- The `ci-python` publish and the Hub Overview push leave Docker Hub out, with a notice, when its secrets are not set or the variable `DOCKERHUB_PUBLISH` is `false`. With the secrets set, Docker Hub is published as before (REL-PUB-002).
- Every reusable workflow takes `runs_on`, default `"ubuntu-24.04"` (PDO-NJORD-001).
- `python-quality.yml` takes `license_own_package`: the license gate leaves out the caller's own package, matched by its exact name, as the commondevops gate does (SC-LIC-004, PDO-DES-01).
- `python-release.yml` takes `sign` and `attest`; `python-mutation.yml` takes `uv_workspace`; `python-quality.yml` takes `container_user`.
- `python-scripts.yml` uploads `python-scripts-reports-*` with `bandit.json` and `pip-audit.json`, and the shield writes `semgrep.json`.
- This repository sends its scan reports to DefectDojo through commondevops `common-scan-upload` on a push to `main`, a manual run and the weekly run, while the variable `DEFECTDOJO_URL` is set (CI-071, CMN-SCANUPLOAD-002). The fixture reports stay out, because the fixtures hold findings on purpose.
- `python-scripts.yml` takes `lint_folders` (more folders for ruff and the format check), `audit` (pip-audit in mode gates, off by default) and the optional secret `guardrails_token`, which checks out only the submodule that holds `profile` (PDO-SCRIPTSFIT-001).
- `python-mutation.yml` takes the optional secret `guardrails_token` with the same meaning (PDO-MUTPROFILE-001).

### Changed

- The containerdevops pin moves from 6.27.0 to 6.28.0 (`46242787982d0d0ada255945672c7884c1480dfc`) in the `ci-python` image pipeline, its `scripts_ref`, the Hub Overview push and the registry sweep. In the `ci-python` publish, a failed cosign signature, attestation, provenance or platform check now fails the job, and the lint job runs with ci-lint 6.36.0 (PDO-PIN-019-T5).
- **Breaking.** The licence of the repository, the package and the `ci-python` image changes from MIT to Apache-2.0, with a `NOTICE` file (PDO-NJORD-001-T1, SC-LIC-003).
- **Breaking.** `python-quality.yml` runs its job containers as `container_user` (default `1001:1001`) instead of root, so `app_install_command` cannot use `apt-get` or write outside the workspace and `HOME`. A test job with `test_compose_file` stays root. The shield no longer downloads gitleaks when the image lacks it (PDO-SEC-01).
- **Breaking.** `python-release.yml` needs a committed `uv.lock`, a tag equal to the project version and metadata that passes `twine check --strict`. It signs and publishes through commondevops `common-release-sign`, so a release gains `.sigstore.json` files and a `.sha256` for the SBOM, and a published asset is never replaced (PDO-BUG-04, SC-SIGN-001).
- **Breaking.** The SBOM in the quality bundle is `sbom-cdx.json`, not `sbom-cyclonedx.json`.
- With `uv_workspace`, `deptry` runs in each workspace member. Only the static job runs ruff.
- The self-repository guard reads `job.workflow_repository`, so it holds under another owner.
- **Breaking.** The license gate of `python-quality.yml` now runs. Until this release the step ran a script with no entry point, so SC-LIC-001 checked nothing; a caller with a denied license, or without an SPDX SBOM, now fails. `NOASSERTION` in `licenseConcluded` no longer hides `licenseDeclared`, deny and allow entries match whole SPDX ids (a `GPL` entry no longer matches `LGPL`), `AND`/`OR` expressions are read, and an SBOM without a package list fails (PDO-AUDIT22-001).
- **Breaking.** A `recorded_mi` value below `min_maintainability_index` fails unless `docs/guardrail-deviations.yml` has an approved, unexpired entry with that `key` and a `repo_value` at or below it (PY-CPLX-002, CI-067).
- **Breaking.** A `license_deny_list` that drops an org entry, including `[]`, fails unless `docs/guardrail-deviations.yml` has an approved, unexpired entry with `key: license_deny_list` whose `repo_value` the list covers. Remove the input to keep the org list (SC-LIC-001, CI-067).
- **Breaking.** `type_coverage_min`, `imprecision_lt_percent`, `any_exprs_per_kloc_lt` and `vuln_high_max` are read from the profile. A caller profile that holds them sets them on any tier, and a value looser than guardrails 1.25.3 needs a deviation with that `key` (PDO-AUDIT22-001).
- **Breaking.** A coverage, complexity, maintainability or docstring floor of a caller profile that is looser than the org one fails unless `docs/guardrail-deviations.yml` has an approved, unexpired entry with that `key` and a `repo_value` that covers it. This holds for `python-quality.yml` and for the `profile` of `python-scripts.yml`. Stricter floors need no record (PDO-AUDIT22-001-T20).
- The quality comment of a pull request is updated in place.
- The Dependabot uv cooldown is 8 days, and the two pip entries attach the git registry with `insecure-external-code-execution: allow` (SC-DEP-005).
- The seven vendored copies of the suppression checker, which nothing ran, are deleted. The workflows run the pinned one.
- Every commondevops pin moves from v6.33.0 to v6.36.1, and the ci-lint image of the shield job and the ci-supply-chain image of `common-supply-chain.yml` move to the 6.36.0 digests. `ops-repo-ci` gets `scaffold_token` and runs the Dependabot policy check (PDO-PIN-019).

### Removed

- The composite action `qa-install-toolchain`, which no workflow used and which downloaded syft and grype without `--fail` or a timeout, and its four syft and grype pin files. A caller that names it at `main` must stay on a release (PDO-PIN-019).

### Fixed

- The project version and the example pins in the README, `docs/workflows.md` and `examples/` name the release; a test compares them with this file (PDO-BUG-08).
- The static tools leave out virtual environments, `build/`, `dist/`, `node_modules/`, `docs/guardrails` and nested git checkouts. jscpd kept only its last `--ignore`, so `.venv` was scanned (PDO-BUG-02).
- The scheduled mode of `python-scripts.yml` stages each module at its own path, treats `*_test.py` as a test, and creates the folder of an `also_copy` file (PDO-ALSOCOPY-001).
- A warning during the import of `conftest.py` no longer fails the Hypothesis profile gate (PDO-PROFILEOUT-001).
- `setup-uv-python` runs `apt-get` for gzip only as root. A non-root job in an image without gzip unpacks uv through a Python stand-in for `gzip -d`, so the static, supply-chain and test jobs run in the published `ci-python` image as `container_user` (PDO-SEC-01).
- `ci-python` Debian installs gzip and the current jq package; the old jq pin was gone from the package index, so the image did not build.
- The threshold drift check compares block lists, nested values and quoted `#`; the mutation gate refuses a boolean count; `scripts.radon_metrics` can be imported first; the vendored profiles carry the keys of guardrails 1.25.3.

## [4.1.0] - 2026-12-23

### Added

- `python-mutation.yml` takes `test_compose_file` and `test_compose_services`, with the meaning they have in `python-quality.yml`, for a caller whose tests need a database. `fixtures/database` runs it each week (PDO-MUTDB-001).
- The weekly end-of-life watch also reads the Debian, Alpine and Node bases of ci-python (PDO-EOL-001).

### Changed

- The end-of-life watch calls commondevops `common-eol-watch` instead of an inline script. A version that endoflife.date does not know now fails the job. Before, it was only a warning (CI-035).
- setup-uv 10.4.2, setup-node 7.2.0, setup-python 7.1.0 and upload-artifact 7.0.2 in every workflow, composite action and example. Dependabot now also reads the composite actions (PDO-ACTIONDIR-001).
- Pins commondevops v6.33.0 and containerdevops 6.27.0. The seven files of the suppression checker are the copies of that release, and `check_vendored_copies` compares them on each pull request.

## [4.0.3] - 2026-12-23

### Changed

- `python-quality.yml`, `scripts/check-consumer-quality.sh` and the image docs pin ci-python 4.0.2 (jscpd 5.4.3): Debian index `sha256:7ad218c7…`, linux/amd64 `sha256:92eca37f…`; Alpine index `sha256:2e3f068b…`, linux/amd64 `sha256:79bfd22d…` (CI-062). Both indexes pass `cosign verify` with the containerdevops publish identity.

## [4.0.2] - 2026-12-23

### Changed

- The ci-python image and `.github/dependencies/jscpd` install jscpd 5.4.3, up from 5.3.2, from regenerated lockfiles. 5.4.4 is inside the 7-day cooldown. The Dependabot npm job could not commit this update (HTTP 400), so it is bumped by hand (SC-DEP-001, PDO-JSCPDBUMP-001).
- The image structure test checks the jscpd version (DOCKER-TEST-001).

## [4.0.1] - 2026-12-22

### Fixed

- `python-release.yml` resolves the DevOps checkout in the workspace root. In 4.0.0 that step ran before the checkout in the caller's `working_directory`, so every caller with a `working_directory` other than `.` failed to start it. A test fails any run step before the checkout that inherits the caller's folder (CI-035).

## [4.0.0] - 2026-12-22

### Breaking: a caller changes its call

- `python-release.yml` now needs `build_constraints` (a hash-locked build backend file, as in `python-package.yml`) and, for callers other than `pirlruc/pydevops`, `devops_repository` and `devops_ref` with the CI-034 guard. It pins uv to `uv-version.txt`, builds with `--require-hashes`, installs cyclonedx-bom from `.github/dependencies/cyclonedx/requirements.txt` with hashes, reads the SBOM from the `uv sync` environment, and runs harden-runner (CI-039, PDO-GATEREAD-001).

### Changed: stricter, can turn a caller red

- `python-mutation.yml` and `python-scripts.yml` in scheduled mode default the job timeout to 60 minutes, down from 90 (CI-003). Both take `timeout_minutes`; a caller that needs more records a deviation (PDO-GATEREAD-001).
- `python-quality.yml` fails when `ruff format --check` would reformat a file. It wrote the result and never read it. The failure names the files, and a missing report fails too (PY-QUAL-001, PY-RUN-002, PDO-GATEREAD-001).
- The temporary ruff config of `qa-app-install-and-ruff` uses `extend-select`, so the caller's own rule selection is kept and E, F and D are added. It replaced the selection before (CI-051, PDO-GATEREAD-001).
- `python-quality.yml` `typecheck_strict` defaults to `true`. A caller that relied on the old default sets `false` and records a deviation (PY-RUN-005, PDO-GATEREAD-001).
- `python-scripts.yml` fails when an authored module is missing from the coverage report. A module that no test imports was never checked (CI-035, PY-TEST-002, PDO-GATEREAD-001).

### Changed: self-CI gates

- `devops-ci.yml` `ci-scripts` and `scripts/check-ci-local.sh` run Radon CC and MI over every authored module of `scripts/` and `src/` at the profile floors (CC 8, MI above 40), and keep the cap of 5 on `scripts/quality_gates`. They covered `scripts/quality_gates` only. Seven blocks and eight modules were over the floors and are refactored without a behaviour change (PY-CPLX-001, PY-CPLX-002, PDO-SELFGATE-001).
- The same jobs check statement and branch coverage of each authored module with `scripts/coverage_modules.py`, and fail on a module the report does not measure or on an empty report. They checked the 95% total only, and 19 modules were below it (PY-TEST-002, PDO-SELFGATE-001).
- The same jobs run `mypy` with `strict = true` and `ruff format --check`. Authored code, tests and the PyYAML stubs now pass; the vendored scaffold modules in `scripts/vendored_modules.txt` stay out of mypy and the format check (PY-RUN-002, PY-RUN-005, PDO-SELFGATE-001).

### Fixed

- `scripts/gate-aggregate.sh` fails on a cancelled step. Only a skipped step is no finding; a cancelled one never finished its check (CI-035, PDO-AGGCANCEL-001).
- Artifacts of `python-mutation.yml`, `python-scripts.yml` and `python-package.yml` are kept 1 day, not 7 (CI-041, PDO-GATEREAD-001).
- `python-scripts.yml` treats `conftest.py` and `*_test.py` as test code, so vulture no longer flags pytest fixtures (PY-QUAL-003, PDO-GATEREAD-001).
- The pip-audit step of `devops-ci.yml` fails on any finding. It counted only medium, high and critical, but pip-audit reports no severity, so it never failed (PY-SEC-004, PDO-GATEREAD-001).
- `docs/workflows.md` documents `typecheck_strict`, `license_allow_list`, and the `python-codeql.yml` inputs.

## [3.18.1] - 2026-12-22

### Changed

- `python-quality.yml`, `scripts/check-consumer-quality.sh` and the image docs pin ci-python 3.18.0: Debian index `sha256:e96b8d92…`, linux/amd64 `sha256:b98a5246…`; Alpine index `sha256:f1dbc381…`, linux/amd64 `sha256:8015260a…` (CI-062). Both indexes pass `cosign verify` with the containerdevops publish identity.

## [3.18.0] - 2026-12-22

### Changed

- Pins commondevops v6.31.0 and containerdevops 6.26.0. The registry sweep lists with `packages: read` and holds `packages: write` only in its delete job.
- `devops-ci.yml` turns on `check_rescan_parity`: a pull request fails when a weekly rescan entry of ci-python uses another ignore file or other dockle exemptions than the image build (CI-047, PDO-RESCANPARITY-001).
- The ci-python Dockerfiles look up uid and gid 1000 in `/etc/passwd` and `/etc/group` before they add the `ci` user. BusyBox `id -u 1000` reads 1000 as a name, so an Alpine base that already had uid 1000 would get a second entry (DOCKER-LINT-005, PDO-RESCANPARITY-001).

### Added

- ci-python structure test: a `vulture --version` command test, and a test for exactly one passwd and one group entry with id 1000.

### Fixed

- `devops-ci.yml` runs the scripts tests when only `src/` changes.
- `hub-description.yml` has a concurrency group (CI-002). `publish-pypi.yml` drops a concurrency branch that a dispatch-only workflow never used (CI-058).
- The Hub Overview shows how to verify the keyless signature of a pinned digest; it no longer says signing is skipped. `docs/workflows.md` no longer calls this repository private. The caller examples pin 3.18.0 (DOC-PUB-001).

## [3.17.0] - 2026-12-22

### Added

- `python-scripts.yml`: the pull-request gates of a repository of flat scripts with no package. The tools install from the caller's hash-locked requirements, and `scripts/python_scripts_gates.sh` runs ruff, mypy, interrogate, pydoclint, vulture, deptry, bandit and pytest with branch coverage. `scripts/scripts_floors.py` then checks the coverage, complexity and maintainability of each module against the caller profile, and fails closed on an empty report or a module radon did not measure (PY-TEST-002, PY-CPLX-001, PY-CPLX-002, CI-035, PDO-SCRIPTS-001).
- `python-scripts.yml` `mode: scheduled`, for a schedule: pip-audit on every lock (PY-SEC-004, CI-029) and the mutation score of the staged modules against `mutation_score_min` (PY-TEST-005). `mutation_exclude` and `also_copy` adjust the staging. `devops-scheduled.yml` runs it on `fixtures/flat` (PDO-SCRIPTS-001).
- `devops-ci.yml` runs `python-scripts.yml` on `fixtures/flat` (`scripts-smoke`), and fails a Dependabot pull request that changes `docker/` through `common-image-guard` (PDO-IMGGUARD-001). Both are in the required job.

### Changed

- Pins commondevops v6.30.0 and containerdevops 6.25.0.
- `devops-scheduled.yml` lists the old `ci-run-*` versions of `ci-python` through containerdevops `container-registry-sweep`, weekly and without deleting (CDO-SWEEP-001).

## [3.16.0] - 2026-12-22

### Changed: stricter, can turn a caller red

- `python-quality.yml`, `python-mutation.yml` and `python-package.yml` accept `devops_ref` only as a full commit SHA or a release tag such as `3.15.0`. A branch name fails the job, because these jobs hold secrets (CI-034, PDO-REFGUARD-001).

### Added

- `tests/test_devops_ref_guard.py` checks that the three copies of the guard are equal and runs it against good and bad refs.

## [3.15.0] - 2026-12-22

### Added

- `python-package.yml`: builds the wheel and the source archive with a hash-locked build backend, checks the metadata and the version, installs the wheel in a clean environment and imports it, and uploads one artifact. Runtime dependencies install only from a hash-locked `runtime_requirements` file (CI-039). It needs `contents: read`; the PyPI upload stays in the caller (CI-035, CI-052, PDO-PKGBUILD-001).

## [3.14.1] - 2026-12-22

### Changed

- `python-quality.yml` runs the static, supply-chain and test jobs in the ci-python 3.14.0 `linux/amd64` manifest `sha256:d0c26f92…`, which ships vulture 2.16 for `vulture_deptry_gate`. The Hub and Packages pages list 3.14.0.
- `common-supply-chain.yml` runs in the ci-supply-chain digest that commondevops v6.29.0 uses.

## [3.14.0] - 2026-12-22

### Changed: stricter, can turn a caller red

- The mutation score gate reads `mutation_score_min` from the caller profile (`MUTMUT_PROFILE`, default `docs/guardrails/python/profile.thresholds.yml`). A missing file or key fails. `MUTMUT_MIN_SCORE` can only raise the floor; a lower value fails (PY-TEST-005, PDO-MUT-001).
- The secrets scan reads `.gitleaks.toml` from `working_directory` when that file exists, before the one in the repository root. The job log names the file in use (PDO-SECRETS-001).

### Added

- `vulture_deptry_gate` input of `python-quality.yml`: vulture and deptry fail the job on dead code or a dependency finding (PY-QUAL-003). ci-python ships vulture 2.16 from this release; pydevops 3.14.1 pins that image. Off by default.
- `hypothesis_profile` input: pytest runs with that Hypothesis profile, and the job fails unless `tests/conftest.py` registers it with `derandomize=True` (PY-TEST-004).
- `python-mutation.yml`: scheduled mutation testing with the floor from the caller profile and a `mutation_score` output (PY-TEST-005, PDO-TOOLS-001).

### Fixed

- The weekly mutation job runs again. mutmut 3.8.0 fails on pytest 9.1 (`'Function' object has no attribute '_nodeid'`), and its separate environment could not import the test dependencies. mutmut 3.10.0 is in the `mutation` group of `uv.lock`, and `.github/dependencies/mutmut` is removed. mutmut copies `.github`, which the list-input tests read. A local run scores 87.12% against the 85% floor.
- Pylint runs with `src` and `tests` on `PYTHONPATH`, so `import conftest` in a test no longer counts as an import error in the issues-per-KLoC gate (PDO-LINT-001).

### Changed

- The docs say why the Any-density and high-vulnerability caps come from the tier: the org Python profile has no key for them (PDO-CAP-001).
- `scripts/check-ci-local.sh` runs the cyclomatic complexity cap and the maintainability floor of the scripts job, as CI does.

## [3.13.1] - 2026-12-22

### Changed

- The `python-quality.yml` jobs run in ci-python 3.13.0 (linux/amd64 `sha256:6450e57f…`), which ships uv. `scripts/check-consumer-quality.sh` and the registry docs pin the same release (PDO-WAVE6-001-T4).
- The weekly rescans of ci-python verify the cosign signature of the image they scan. Self-CI fails when a ci-python pin is not the newest published digest (CI-062).

## [3.13.0] - 2026-12-22

### Changed: stricter, can turn a caller red

- A caller with a `src/` directory has its coverage measured on `src`. With `--cov=.`, a module no test imported never reached the report, so it did not lower the figure. It now counts as missed, and tests are no longer counted (PY-TEST-002, PDO-COVSRC-001).

### Added

- ci-python ships `uv` on `PATH` in the Debian and Alpine images, so a job can run `uv sync` in the image (PDO-IMG-003).

### Changed

- `ci-python-image.yml` calls the containerdevops image pipeline (6.24.1). A release publishes only after a blocking library scan with `docker/ci-python/.trivyignore.yaml`, dockle and the structure test pass, and only when `docker/ci-python/` changed since the last tag that published. Before, each release republished both images behind only the advisory scan (PDO-IMG-002).
- `hub-description.yml` calls containerdevops 6.24.1. Every containerdevops pin is 6.24.1 (PDO-WAVE6-001-T2).
- The library ignore lists setuptools 70.3.0, which only the SBOMs that pip and virtualenv ship report, and the rsa crate in the uv binary. Each entry expires on 2027-01-05 and cites the SC-TRIAGE-001 deviation in `docs/guardrail-deviations.yml`.

### Fixed

- The harness case of `python-release` passes on the fixture and fails on a missing directory. On a branch the call builds and attests, and it publishes nothing.

## [3.12.0] - 2026-12-22

### Changed: stricter, can turn a caller red

- `python-quality.yml` has one concurrency group per caller workflow, ref, directory, Python version, and the new `concurrency_suffix` input. A newer push cancels the older run of the same call. A caller that calls the workflow twice in one run for the same directory and Python version passes a different `concurrency_suffix` to each call (CI-058, PDO-CONC-001).
- `generated_paths` splits on commas, spaces, and line breaks. An entry after a line break used to be ignored; it is now checked, and an absolute path or `..` fails the job (CI-035, PDO-LISTALL-001).
- An unknown quality phase fails instead of running nothing.
- The shield phase fails when `semgrep` is not on `PATH`. It no longer installs one from an unhashed spec (CI-039).
- The DAST job waits for the Compose health checks (`up --wait`), installs Locust from a hash lock, and fails when the report copy or the teardown fails.

### Added

- `concurrency_suffix` input of `python-quality.yml`. Artifact names carry it, cleaned of `/` and other characters an artifact name cannot hold.
- `fixtures/quality`, a package that passes every gate, and `fixtures/harness/cases.yml` for the commondevops caller harness (PDO-REQUIRED-001).
- Self-CI calls `python-quality.yml` on the fixture, and one `required` job needs every other job (CI-032).
- `docs/issues.yml` lists the open Epics PDO-LINT-001 and PDO-SECRETS-001 (#319, #329), which existed only on GitHub, and the Epics filed from earlier reviews.
- Proposal PDO-SCRIPTS-001: a flat-script mode for `python-quality.yml`. Issue text only.

### Changed

- No `python-quality.yml` job requests `actions: write`, and `devops-coordinates` requests no scope (CI-025). Callers can grant `actions: read` and `packages: read` instead.
- `common-supply-chain.yml`, `python-release.yml`, and `python-codeql.yml` have a concurrency group without the run id (CI-058).
- The ci-lint job image is the 6.22.0 digest.
- Self-CI uses commondevops v6.29.0: `ops-repo-ci` (workflow lint, docs, secrets, Scorecard, workflow policy), the suppression diff, scaffold verify, and CodeQL. The weekly workflow uses the security orchestrator, which rescans the images of the newest release instead of a fixed 3.10.1 digest (CI-029).
- `scripts/check-ci-local.sh` runs the commondevops jobs of `devops-ci.yml` with the pinned version (`scripts/run-ops-local.sh`), the scripts package gates, and the hash-lock installs.
- Guardrails and github-scaffold 1.23.0. The vendored Python profile has `mutation_score_min`.

### Fixed

- The mutmut lock pins every transitive package with hashes. The weekly mutation job could not install since 3.11.0 (CI-039).
- filelock 4.6.0 in `uv.lock` and both ci-python requirement locks (Dependabot alerts on 4.2.x).
- `release-digests` runs only after both publish jobs succeed, and says so in its condition (CI-071). The self-CI security aggregates, which ignored some results, are replaced by the `required` job.

### Removed

- The unused zizmor and semgrep requirement files and their Dependabot entries, `scripts/check-ci-docker.sh`, and `scripts/ci-steps.sh`.
- The SARIF upload steps of the shield action. The job has no `security-events` scope, so they never uploaded.

## [3.11.4] - 2026-12-16

### Fixed

- `pip-audit` reads the consumer `uv.lock` or `requirements*.txt` when one is present. The tool environment is audited only when the consumer has neither.

## [3.11.3] - 2026-11-26

### Fixed

- The release install check checks out the repository. `gh` still runs git to find the host, so `GH_REPO` alone did not stop the "not a git repository" failure.

## [3.11.2] - 2026-11-26

### Fixed

- The release install check sets `GH_REPO`. The job does not check out the repository, so `gh` could not tell which release to download.

## [3.11.1] - 2026-11-26

### Fixed

- The quality report job no longer passes `retention-days` to `actions/download-artifact`. That input belongs on the upload.

## [3.11.0] - 2026-11-26

### Added

- `generated_paths` skips generated trees in ruff, pylint, mypy, radon, pydoclint, interrogate, and bandit. The top-level `scripts` directory stays out of those scans. A package named `scripts` is scanned.
- `python-release.yml` writes a `.sha256` sidecar for each distribution and adds a `pip install` line with `#sha256=` to the release notes. A second job installs the wheel in a clean interpreter image.
- A daily artifact sweep caller.

### Fixed

- The Thursday rescan reads the published 3.10.1 digests and adds a blocking Alpine library scan.
- `python-quality` runs the published 3.10.1 ci-python digest. The ZAP copy step reads the workspace from the environment (CI-037). The Compose download retries (CI-054).
- Mutmut is installed from a hash-locked requirements file (CI-039).
- The final image removes the base image's pip. The quality venv still has pip, because pip-audit imports it. PDO-IMG-002 stays open. This tag does not move the digest the quality jobs pull.

## [3.10.1] - 2026-11-24

### Fixed

- The release digest job checks out commondevops. The previous pin checked out this repository and could not find `scripts/append-release-digests.sh`.
- A weekly job rescans the published ci-python 3.10.0 images and uploads the posture categories on the default branch (CI-047).
- The load-smoke step reads the workspace from the environment (CI-037).

### Changed

- Self-CI pins commondevops v6.9.0 and containerdevops 6.8.0. Job containers use the 6.8.0 ci-lint and ci-supply-chain manifests.

## [3.10.0] - 2026-11-23

### Fixed

- The ci-python build sets OCI title and description. The local tag is `ci-python:ci`, and that string was becoming the image title.
- The shield job no longer requests `security-events: write`. It checks out code and does not upload SARIF (CI-042).
- The Debian and Alpine bases are inside the 30-day age gate. Alpine git is `2.54.1-r0` and jq is `1.8.2_git20261021-r2`.

### Changed

- `docs/guardrails` is 1.17.0 and `.github/scaffold` is 1.14.0.
- Image builds and the Hub caller pin containerdevops 6.7.0.
- The README and the caller example pin `3.10.0`.

## [3.9.0] - 2026-11-22

### Changed

- `python-quality.yml` no longer creates a GitHub Release. Callers use `python-release.yml` and grant `contents: read` on the quality job.
- The supported interpreter list includes 3.14. The default test matrix stays 3.13.
- The README and the caller example pin `3.9.0`.

### Fixed

- Ruff check extends the project config, so `line-length` is no longer forced to 88.
- The quality bundle finds radon and mypy in the DevOps and app virtualenvs.
- Docstring coverage accepts the interrogate 1.7 summary table.
- Radon, pylint, and ruff skip `scripts/` and `.github/`. Vendored doc checkers are not the library. Radon ignores a directory named `scripts` because `--exclude` does not.
- The High mypy line-precision ceiling is 25%. mypy counts PEP 695 type variables as imprecise lines, and the any-exprs gate remains the Any budget.

## [3.8.0] - 2026-11-22

### Added

- `container_username` and `container_token` let a caller outside this account pull the private `ci-python` and `ci-lint` images.
- `python_versions` runs the test job on each listed interpreter. The report still reads coverage from `python_version`.
- `python-codeql.yml` runs CodeQL for Python. A private repository without code scanning sets `run_codeql: false`.
- `scripts/check-consumer-quality.sh` runs the quality bundle inside `ci-python` against a caller checkout.
- `examples/publish-pypi.yml` shows a manual PyPI publish that validates the tag in an environment variable.

### Changed

- The README and the caller example pin `3.8.0`.

## [3.7.1] - 2026-11-20

### Changed

- When `test_compose_file` is set, the test job uses the runner host network so tests can reach published ports.

## [3.7.0] - 2026-11-20

### Added

- `uv_workspace` installs a uv workspace with `uv sync --all-packages --all-extras --frozen`.
- `test_compose_file` and `test_compose_services` start Compose services before the test phase and tear them down afterwards. The test job mounts the runner Docker socket only when a compose file is set.

### Changed

- pylint, mypy, pydoclint, and radon skip `.venv` (PDO-VENV-001).

## [3.6.0] - 2026-11-13

### Added

- `python-release.yml` builds a sdist and a wheel, writes a CycloneDX SBOM, attests the files, and attaches them to the GitHub Release. PyPI Trusted Publishing stays in the caller.

### Changed

- Bandit reads `[tool.bandit]` when `pyproject.toml` has that table, so a consumer exclude list applies.
- `license_deny_list` defaults to the org list: AGPL-3.0, SSPL-1.0, BUSL-1.1, Commons-Clause, and CC-BY-NC.

## [3.5.0] - 2026-11-07

### Added

- `ci-python-image` appends the published image digests to the GitHub Release.

### Changed

- Callers pin commondevops 6.1.0 (`2c5e1ebe9797828128e01f3941b5a02650abe59a`) and containerdevops 6.5.0 (`b8c0746603eefdc89571b17c62d1e965b28ff31f`).
- Image publish passes `environment: release` only on a release event. CI-032 and REL-PUB-004 are retired.

## [3.4.0] - 2026-11-07

### Changed

- Runners in the quality, publish, and devops workflows are `ubuntu-24.04`.
  The path-detect and scripts jobs set `timeout-minutes`.
- The Scorecard job also runs when `pyproject.toml` or `uv.lock` changes.
  `devops-ci` and `devops-scheduled` have an always-on security aggregate.
- Callers pin commondevops 6.0.1. Scaffold verify receives `packs_token`.
  Guardrails 1.15.0 and github-scaffold 1.12.0. Dependabot updates
  submodules outside the grouped pull request. SC-SIGN-001 is retired
  because the repo is public and signs keyless.

## [3.3.10] - 2026-10-31

### Fixed

- The reporting job runs the consolidator and the pull-request comment as
  modules. Running them as files left `scripts` off `sys.path`, so a green
  gate still failed the job.

## [3.3.9] - 2026-10-31

### Fixed

- pip-audit 2.10 writes `{"dependencies": [...]}`. The gate accepts that
  object as well as the older JSON array.
- Publish workflow pins `pypa/gh-action-pypi-publish` v1.14.3. v1.14.2 is
  GHSA-5xjx-3w67-w9x9.

## [3.3.8] - 2026-10-31

### Fixed

- `installable_app: false` now skips mypy. The composite action receives
  that boolean as the string `false`, so the old comparison kept package mode.

## [3.3.7] - 2026-10-31

### Fixed

- Pylint also gets `--ignore=.devops,build,.gradle`. `ignore-paths` was
  not enough, and the static job stayed inside pylint until it was cancelled.

## [3.3.6] - 2026-10-31

### Fixed

- The static phase names each tool as it starts, ignores `.devops` even
  when pylint is given an absolute path, and uses the image `jscpd`
  instead of `npx` when that binary is present.

## [3.3.5] - 2026-10-31

### Fixed

- The static, supply-chain, and test jobs install uv before `uv sync`.
  `ci-python` does not ship uv, so those steps exited 127.

## [3.3.4] - 2026-10-31

### Fixed

- `setup-uv-python` installs `gzip` when the image does not have it.
  `ci-lint` can download the uv archive and then fail to unpack it.

## [3.3.3] - 2026-10-31

### Fixed

- The shield action uses gitleaks and semgrep already on `PATH`. `ci-lint`
  ships both and has no `sudo` or `curl`, so the download step was failing
  before a report existed. A missing `jq` is counted with `python3`.

## [3.3.2] - 2026-10-31

### Fixed

- python-quality job containers run as root. `ci-lint` and `ci-python` are
  built as uid 1000, which cannot write the runner temp directory, and
  `ci-lint` has no git. The shield job mounts the runner git.
  No image republish.

## [3.3.1] - 2026-10-28

### Changed

- Job containers and the Hub/GHCR pages record the 3.3.0 manifests.
  Actions pins are the `linux/amd64` image manifests. Debian index
  `sha256:0aef20d62a9a5bee8ba7d5650bbd3a82e4d2f7535acb386207dc9670e597269a`,
  linux/amd64
  `sha256:894d5ae1d9bd55d68262f4ed65cd6f57d7186038d7e8e8668dba443ee0ebfbbd`.
  Alpine index
  `sha256:5496e75f1c811cccee3542bfcd21ee62467cea91ce5c9945de76ecc59dcca524`,
  linux/amd64
  `sha256:cb118f77b1251dffdd0a4d1ae95dfb7ba1c4653b86aeff6e577ae622bdab3f05`.
  No image republish. Tags 3.2.3 through 3.3.0 stay put.

## [3.3.0] - 2026-10-28

### Changed

- Mutmut covers `scripts/` again. Vendored `lint-doc-links.py` and
  `validate-yaml.py` stay out of the mutation set, matching coverage.
  The 85% gate is unchanged. Local score is 87.46% (4448 killed, 638 survived).
- commondevops callers pin tag 5.6.2
  (`b85f95bbac8ba7d82eb90d1d84d1b8d1e8590a12`). Job containers use the
  5.6.1 linux/amd64 manifests. containerdevops callers pin tag 6.3.6
  (`b419c24cbaf09f39d73fa0146a71155f1a4fbd54`).
  Tags `3.2.3` through `3.2.10` stay put.
- uv security updates use one Dependabot group (`applies-to: security-updates`).
  Version updates stay in `all-dependencies`.

### Fixed

- Dependabot pull requests pass `DEPENDABOT_GITHUB_TOKEN` into scaffold
  and doc verify. Actions runs pass `COMMONDEVOPS_READ_TOKEN`.
- virtualenv is 21.14.13 (CVE-2026-115586). The 7-day uv window still
  hides that upload, so `exclude-newer-package` allows virtualenv through
  2026-10-23. Drop that override after 2026-10-30.
- The ci-python npm lock installs jscpd 5.3.2. jscpd 4.0.5 pulled
  spark-md5 3.0.2, which grant denies (WTFPL).
- ci-python pip locks pin filelock 4.2.4. 4.0.9 in
  `docker/ci-python/requirements.txt` is CVE-2026-112940.
- The Alpine pip lock pins msgpack 1.2.3. 1.2.2 is GHSA-j586-36cw-2gc2.

## [3.2.10] - 2026-10-28

### Changed

- The README caller example pins `python-quality.yml@3.2.9`. The
  annotated-tag example is `3.2.9`.
- Mutmut `source_paths` is the modules whose 3.2.7 run already scored
  at least 85% (3451 killed, 1634 survived, 67.87% across all of
  `scripts/`). The gate stays 85%. `no_tests` modules were already
  outside that score.

## [3.2.9] - 2026-10-28

### Fixed

- The quality job image returns to the pullable ci-lint digest.
  5.5.0 is a private package. Other repositories get
  `manifest unknown`.

## [3.2.8] - 2026-10-28

### Changed

- The quality job image is ci-lint 5.5.0 linux/amd64
  `sha256:4d96a0235459c9e2cc724a724f42008dcdc3294940c57edb8b33b11e38efddba`.

## [3.2.7] - 2026-10-27

### Fixed

- Stats collection aliases ``Function._nodeid`` for pytest 9. mutmut 3.8
  still reads the private attribute, and 3.2.6 stopped there.

## [3.2.6] - 2026-10-27

### Fixed

- Mutmut `source_paths` is `scripts`. The default guess is `src`, whose
  only module is an empty package, so 3.2.5 stopped with no covered mutant.

## [3.2.5] - 2026-10-27

### Fixed

- Mutmut stats collection copies `scripts` and `src` into the mutant tree.
  The 3.2.4 dispatch still failed with `No module named 'scripts'`.

## [3.2.4] - 2026-10-27

### Changed

- virtualenv is 21.14.11. The withdrawn braces advisory is no longer ignored.
- gitleaks is 8.30.1 and the sentinel image is pinned by digest. grype is 0.121.0.
- Image and Hub callers use containerdevops 6.3.5. Lint callers grant
  `packages: read`. Scan callers grant `actions: read`.
- commondevops stays at 5.4.4 until tag 5.5.1 exists. The ci-lint job
  image stays at 5.3.0 until 5.5.0 is published.
- Quality artifacts keep one day.
- Advisory scan-posture jobs scan `os,library` with ignores off.
- mutmut 3.8 reads `[tool.mutmut]` so the stats pytest does not load coverage.
- Pin github-scaffold **1.10.2** (`c8eddcfb`). Hub verify text names the
  3.2.0 digest.
- commondevops callers pin 5.4.4 (`4a7c8c43`).

## [3.2.2] - 2026-10-23

### Changed

- Pin guardrails **1.13.1** (`1945211a`). No Kotlin consumer. Existing
  caller SHAs are unchanged. This tag does not publish a GitHub Release.
- Hub Overview updates on a push to `main` when `docs/docker-hub*.md`
  changes. That path does not publish an image.

## [3.2.1] - 2026-10-23

### Changed

- Record the published 3.2.0 linux/amd64 manifests. Debian
  `sha256:03cc8582f6751498ed2de1893f05123f1338bc802530dbea0b5b1bf52c3d004c`.
  Alpine
  `sha256:a0d5e489f3f866d9597652187a357dbad575bc2f244597d357260af58e016a83`.
  `python-quality` pins the Debian manifest. This tag does not publish a
  GitHub Release.

## [3.2.0] - 2026-10-23

### Added

- The Thursday token audit checks `GUARDRAILS_READ_TOKEN`,
  `CONTAINERDEVOPS_READ_TOKEN`, and `COMMONDEVOPS_READ_TOKEN`. It does not
  pass a Scorecard token.
- Time-boxed ignore for braces `GHSA-vfj7-8cjw-p6xm` in
  `docker/ci-python/package-lock.json`. jscpd 4.0.5 has no patched braces.
  Review 2027-01-31.

### Changed

- Pin guardrails **1.12.0** and github-scaffold **1.10.0**. Methodology
  links that name the current process cite **1.9.1**.
- Callers pin commondevops **5.4.1**
  (`d03953476f3d5fa1081a0834d9882007ff26dd91`) and containerdevops **6.3.0**
  (`dd884203c9ffe30e4d4da838cc9e88a888a484a1`). The scaffold job grants
  `issues: read`. Scorecard and supply-chain jobs grant `actions: read`
  for the nested SARIF upload.
- `scripts/check-ci-docker.sh` uses ci-lint **5.4.1-alpine**.
- ci-python refreshes certifi, virtualenv, the Debian base, and the jq pin.
- Alpine bases move to Python `sha256:d51c377a…` (created 2026-10-11) and
  Node `sha256:44264a18…` (created 2026-10-21). The previous Python digest
  was 30 days old.
- Mutmut reads `mutmut_pytest.ini` and does not fail on `--cov-fail-under`.
- `python-quality` jobs that pull `ghcr.io/pirlruc` keep `packages: read`
  and `container.credentials`.

## [3.1.2] - 2026-10-02

### Changed

- Publish ci-python to Docker Hub `pirlruc/ci-python`. Debian also gets a
  `-debian` tag. Alpine gets `latest-alpine`.

## [3.1.1] - 2026-10-02

### Changed

- Pin guardrails **1.10.0**.
- `quality-static`, `quality-supply-chain`, and `quality-test` run in
  ci-python **3.1.0**
  `sha256:00b55d327ee2a8c78d4d428281819d64db4fad8a965e2cdb1c1b45c091831101`.
  They install another CPython only when `python_version` is not 3.13.
  Shield runs in ci-lint **5.3.0**. dast stays on the host.

## [3.1.0] - 2026-10-02

### Added

- `ci-python` on DHI Debian 13 (unsuffixed) and Alpine 3.24 (`-alpine`).
  Quality CLIs install from a hashed lock. jscpd comes from `npm ci`.
  syft and grype are the same DHI donors as ci-supply-chain. A local timing
  of apt plus the old syft/grype tarballs was 12s and did not include Node,
  uv, or the twelve quality CLIs, which `python-quality` installs three
  times. The image removes that repeat. SC-SIGN-001 is recorded. REL-PUB-004
  now cites the Hub token; PyPI can use OIDC. `python-quality` stays on the
  host until the published digest exists. Jobs have timeouts. Scheduled
  runs add secrets-sast and supply-chain. zizmor requires full SHA pins.
  Threshold fields are grouped so the pylint attribute disable can go.
  Final stages clear setuid and setgid bits.

## [3.0.2] - 2026-10-02

### Fixed

- Threshold drift requires `GUARDRAILS_READ_TOKEN` and removes the gitlink
  directory before checkout. The previous skip left the content check off,
  and checkout into the existing gitlink fails once the token is set.
  Dependabot still skips the job. Tag only. PyPI publish stays manual.

## [3.0.1] - 2026-10-01

### Added

- `installable_app: false` skips package install, mypy, and coverage floors
  for a `pyproject.toml` that is not an application (PDO-PYPROJECT-001).
- When `docs/guardrails/python/profile.thresholds.yml` is in the app checkout,
  coverage, complexity, maintainability, and docstring floors come from it.
  A missing key fails closed. If the file is absent, the strictness enum
  remains the fallback (PDO-THRESH-002).
- Lockfile urllib3 2.8.0 and virtualenv 21.12.1 (Dependabot).

## [3.0.0] - 2026-10-01

### Breaking

- Cross-repo callers must pass `devops_repository` and `devops_ref` equal to the
  `uses:` pin. `github.workflow_ref` is the caller, so an empty pair no longer
  checks out this repo (CI-034).
- The caller job must grant the permission union. See
  `examples/call-python-quality.yml`.
- DevOps `uv sync` and `uv run` use Python 3.13. `python_version` applies to
  the application only.
- mypy's exit code fails the quality script. `typecheck_strict: true` adds
  `--strict`.
- A missing SPDX SBOM fails the license gate. Semgrep findings block at Medium
  as well as High.

### Changed

- `docs/guardrails` tag **1.9.0** (`16a2c95c…`); `.github/scaffold` tag **1.8.0**
  (`ac9059fd…`). Decision links cite methodologies **1.8.0**.
- commondevops pin is **5.2.6** (`8aad4ba4…`).
- uv pin is **0.12.0**. `exclude-newer` is 7 days. pytest-cov is installed with
  `uv tool install pytest --with pytest-cov`.
- Quality artifacts keep 7 days. `mutmut-results` keeps 1 day.
- ruff 0.16.8, locust 2.46.6, toml-sort 0.25.0, typos 1.50.2.
- CI-032 and REL-PUB-004 recorded. The repository returns to private.
- Dependabot `registries: github-private` is attached to `uv`, `npm`, and
  `pre-commit` as well as `github-actions` (SC-DEP-005). `pip` stays off that
  registry.
- jscpd pin is **5.3.2** (exact). The Dependabot updater could not open the
  5.2.0 → 5.3.2 pull request. `--format python` and the JSON percentage path
  still match `scripts/ci_run_quality.sh`.

## [2.1.1] - 2026-09-15

### Changed

- Nested [commondevops](https://github.com/pirlruc/commondevops) pin is **5.1.2**
  (`b3c462bed0de4f6475e6be7875c4ababd831acc6`).
- Package version **2.1.1**. `check-ci-docker.sh` default is ci-lint **5.1.1**
  Alpine `sha256:35a82a43…`.

### Fixed

- OpenSSF Scorecard is advisory on this private repo (no `SCORECARD_TOKEN`).
  Blocking `true` plus an empty `repo_token` failed `DevOps CI` on `main`
  after paths-filter started selecting the Scorecard job.

## [2.1.0] - 2026-09-15

### Added

- Root CHANGELOG (REL-CHG-001). Package version matches the git tag (`2.1.0`).
- SHA256 verification for Gitleaks, Syft, and Grype release tarballs.
- `common-secrets-sast.yml` on maintainer CI. Token-free `pins` job (CI-024).

### Changed

- GitHub Release and PyPI tag gates accept unprefixed `X.Y.Z` only (no `v`).
- Locust fails the DAST job when `enable_dast` is true (no `|| true`).
- `pip-audit` exit code is captured separately from JSON parse.
- zizmor and mutmut pins are exact (`zizmor==1.30.1`, `mutmut==3.8.0`).
- Dependabot `cooldown.default-days: 7` on every ecosystem. Caller examples pass
  `caller_pat` instead of `secrets: inherit`.

### Fixed

- `dorny/paths-filter` checkout uses `fetch-depth: 0` (2.0.0 hotfix on `main`).
