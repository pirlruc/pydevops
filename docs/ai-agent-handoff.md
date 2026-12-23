# AI agent handoff — pydevops

**Repository purpose:** Reusable GitHub Actions (“Quality-as-a-Service”) and Python scripts for
Python CI. See [`README.md`](../README.md) and [`docs/workflows.md`](workflows.md).

## Branch / pins (2026-12-23)

| Item | Value |
|------|-------|
| Branch | `main`. Latest release **4.1.0**. The repo is public. |
| `docs/guardrails` | tag **1.23.0** → `dbf920f7bdf22f763221895a05be995aa1bb6bc5` |
| `.github/scaffold` | tag **1.23.0** → `6147210a9d803e4d94833f325843cd50dc27fa9b` |
| commondevops caller pin | v6.33.0 `f7932e71ccde0323e83423dc58a2633d8d1a6341`, one pin in every workflow (CI-034). `ops-repo-ci` runs `check_rescan_parity` and `check_vendored_copies` |
| containerdevops caller pin | **6.27.0** `ddad4e921bbc52089d9b18ca6f1886cf6a3065ef` in `ci-python-image.yml` (container-image-pipeline), `hub-description.yml` and the registry sweep |
| ci-python in `python-quality.yml` | `4.0.2` linux/amd64 `sha256:92eca37f…` (ships vulture 2.16 and jscpd 5.4.3; one uid and gid 1000 entry), signed by the containerdevops pipeline. `ops-repo-ci` fails when a pin is not the newest release digest (`check_published_digests`). The rescans read the newest release and verify its signature |
| Package version | **3.0.1** (`pyproject.toml`, not the release version) |

## Delivery status

| Epic | Status |
|------|--------|
| PDO-001 High floors | Done |
| PDO-002 scaffold adoption | Done |
| PDO-003 license/SBOM reusable | Done — lives in [commondevops](https://github.com/pirlruc/commondevops) |
| PDO-004 Dependabot | Done — T1 config on `main`; T2 Insights 2026-09-13: grouped [`#152`](https://github.com/pirlruc/pydevops/pull/152) (`all-dependencies`, 6 ecosystems). github-actions clones `pirlruc/pydevops` with HTTP 200 after the PAT allowlist included this repo. |
| PDO-006 CI-025 permissions | Done |
| PDO-005 ai-reviewer | **Done** (Wave E) — findings filed [#111](https://github.com/pirlruc/pydevops/issues/111) closed |
| PDO-WF-001 CI docs / consumer pin | Done (this wave) |
| PDO-GATE-001 self-CI floors / Gitleaks pin | Done (this wave) |
| PDO-DEP-001 Dependabot private git | **Done** ([#144](https://github.com/pirlruc/pydevops/issues/144)) — `registries: github-private` on github-actions; PAT includes pydevops (self-clone HTTP 200, 2026-09-13). |
| PDO-PIN-001 guardrails 1.6.0 | Done (this wave) |
| PDO-IMG-001 ci-python | Done — Hub and GHCR 3.1.2 |
| PDO-PKGBUILD-001 package build | Done (3.15.0, `python-package.yml`) |
| PDO-TOOLS-001 tool inputs | T1-T4 done (3.14.0); T5 basedpyright open |
| PDO-REQUIRED-001, PDO-WAVE6-001 | Done 2026-12-22: the caller harness of commondevops v6.30.0 passes unpatched, with containerdevops as the second repository |
| PDO-SCRIPTS-001 flat scripts | Done (3.17.0): `python-scripts.yml` gates and scheduled modes, `fixtures/flat` |
| PDO-IMGGUARD-001 image guard | Done: `image-guard` calls `common-image-guard` with `docker/` and is in the required job |
| PDO-RESCANPARITY-001 rescan parity | Done (3.18.0): `check_rescan_parity`, uid/gid 1000 looked up in the account files, structure tests for one entry each |

## Wave E (2026-09-11)

| Item | Outcome |
|------|---------|
| PR [#132](https://github.com/pirlruc/pydevops/pull/132) semgrep → 1.176.1 | **Closed as superseded.** Clean bump merged as [#137](https://github.com/pirlruc/pydevops/pull/137). |
| PR [#112](https://github.com/pirlruc/pydevops/pull/112) mutmut `>=3.7.0,<4` | **Closed.** Existing `>=3.6.0,<4` already resolves 3.7.0. `mutmut_score_gate.py` is version-agnostic (`killed`/`survived` ints vs `MUTMUT_MIN_SCORE`); 3.7.0 changelog does not change `export-cicd-stats`. |
| PDO-005-T1 | Review of workflows, scripts, composites, Dependabot, docs. Material findings: **PDO-WF-001** (2 tasks), **PDO-GATE-001** (2 tasks). Within budget (2 epics / 6 tasks). Not a no-op. |

## PDO-005-T1 surfaces (what was judged)

- `.github/workflows/` — dispatch-only maintainer CI vs docs claiming PR/push/schedule; in-repo `license_gate.py` still used by `python-quality.yml` (PDO-003 reusable path is optional `common-supply-chain.yml`, not a duplicate bug).
- `scripts/` — `quality_gates` High loads org YAML; `mutmut_score_gate.py` does not sniff mutmut version; `org_thresholds.py` fallbacks match the 1.0.0 profile.
- `.github/actions/qa-secrets-sast` — Gitleaks `8.21.2` hardcoded curl (SC-DEP-001 gap).
- `.github/dependabot.yml` — monthly multi-ecosystem shape OK; `registries:` commented (PDO-DEP-001). Docs still say quarterly.
- Consumer examples — `@v1.2.0` does not exist.

## Dependency pins (post-2.1.0)

| Package | Version |
|---------|---------|
| ruff | 0.16.7 (`[tool.ruff.lint] select = ["E4", "E7", "E9", "F"]`) |
| pylint | 4.0.8 |
| mypy | 2.3.1 |
| locust | 2.46.5 |
| zizmor | `==1.30.1` |
| jscpd | 5.4.3 (`--format python`, JSON `statistics.total.percentage`) |
| semgrep | **1.177.0** (Dependabot #152 folded into the 2.0.0 handoff) |
| mutmut | `==3.10.0` in the `mutation` group of `uv.lock`. `python-mutation.yml` runs it from the project environment |
| harden-runner | 2.21.1 |
| paths-filter | 4.0.3 |
| gitleaks | 8.21.2 + `linux-amd64.sha256` |

Keep `pyproject.toml`, `uv.lock`, `.pre-commit-config.yaml`,
`.github/dependencies/quality-tools/requirements.txt`, and
`github-actions-pins.json` in lockstep (`uv lock` + export script +
`python3 -m scripts.github_actions_pins`).

## Commands

```bash
uv sync
uv run pytest
uv run mypy
uv run ruff format --check scripts src tests --exclude "$(paste -sd, scripts/vendored_modules.txt)"
uv run python -m scripts.radon_authored all
sh scripts/check-ci-local.sh
python3 -m scripts.github_actions_pins --check
python3 .github/scaffold/scripts/issues-sync.py \
  --repo pirlruc/pydevops --yaml docs/issues.yml --validate-only
```

After Wave E backlog merges, sync with approval (`issues-sync.py` write is publishing).

## Known pitfalls

- `python-quality`, `python-mutation` and `python-package` share one `# >>> devops_ref guard` block. Edit all three copies together: `tests/test_devops_ref_guard.py` fails when they differ (CI-034, PDO-REFGUARD-001).
- The Thursday library rescan of ci-python 3.10.0 fails on fixable findings (certifi GHSA-6q48-6c7w-9gw2, msgpack, setuptools, urllib3, containerd). The posture jobs stay non-blocking. The image has to be rebuilt. Do not ignore those CVEs to make the schedule green.
- A test job that sets `test_compose_file` publishes ports on the runner and adds `host.docker.internal:host-gateway`. `ci-python` has no Docker CLI, so the job installs Compose `2.32.4` (`ed1917fb54db184192ea9d0717bcd59e3662ea79db48bff36d3475516c480a6b`) and uses the mounted socket. `--network host` is rejected on the runner network.
- Pytest uses `.venv/bin/pytest` when the caller synced a workspace. The image's pytest does not see that install. Bandit skips `.venv` and `.github/scaffold`; those trees are not the caller's code. Radon, pylint, and ruff skip the top-level `scripts` directory. A package named `scripts` is scanned. `generated_paths` is the input for generated trees. The High line-precision ceiling is 25% because mypy counts PEP 695 type variables as imprecise lines. Any expressions stay on the any-exprs gate.

- Mutmut 3 keeps a survived verdict until that mutant's result is cleared. Adding tests does not re-run mutants whose exit code is already stored. Clear survived (and no-test) entries in `mutants/scripts/**/*.meta` before `mutmut run` when the goal is to kill existing survivors. Killed results can stay cached.
- Self-CI pins commondevops **v6.30.0**. The scaffold job needs `issues: read`. Scorecard and supply-chain jobs need `actions: read` for the nested SARIF upload. Omitting either is a workflow `startup_failure` with no jobs.
- `scripts/check-ci-local.sh` skips `threshold-drift` in the local runner (no token for the private guardrails) and runs `check-threshold-drift.sh` directly. The smoke call needs the private ci-python image; run the fixture by hand with a clean copy of this repository mounted at `/app/.devops` (the host `.venv` does not work in the container), The pinned ci-python 3.13.0 ships uv.
- Docker on this host cannot mount `/tmp`, and its DNS sometimes times out (grype database, PyPI). Use `~/.cache/pydevops-local`, and rerun once before reading a failure as real.
- A src-layout caller sets `[tool.pylint.main] source-roots = ["src"]`. The workflow's pylint cannot import the package otherwise and scores it about 5/10. `fixtures/quality` shows the setting, and `[tool.bandit] exclude_dirs` for test asserts.
- The scaffold sync vendors `check_suppressions.py` and six `suppression_*.py` modules into `scripts/`. They are omitted from coverage and mutation like the other vendored copies, and are tested in commondevops.
- The harness cases are all `github_only`. Most calls pull the private ci-python and ci-lint images, so a push run uses containerdevops as the second repository (`--repository pirlruc/containerdevops`), which can read the package; commondevops cannot and gets "manifest unknown". The local runner leaves out every job with harden-runner, so `python-scripts` is checked locally by running `scripts/python_scripts_gates.sh` on `fixtures/flat`.
- `scripts/radon_metrics.py` cannot be the first module imported from `scripts`: it imports `scripts.quality_gates`, which imports it back. `scripts_floors.py` reads radon JSON itself. `scripts/radon_authored.py` imports `org_thresholds` only, so it runs as `python -m scripts.radon_authored`.
- CI-024: Scorecard, PyPI publish, secrets-sast, and PR comment jobs skip
  `dependabot[bot]`. Token-free `pins` still runs.
- The local runner leaves out the `smoke` and `scripts-smoke` jobs (they need other jobs), so a change to a quality gate reaches the fixture calls only on GitHub. Run the gate on `fixtures/quality` by hand first. A fixture without its own `[tool.ruff]` inherits the pydevops root settings (single quotes); every fixture carries its own, as a caller root does.
- container-structure-test expands `$NAME` (also `$3`) in command `args`, so an awk field reference vanishes. Write such tests with `cut`, `grep -c` and `expectedOutput`; `$(...)` is left alone.
- The local image check: containerdevops `scripts/check-container-local.sh --dockerfile docker/ci-python/Dockerfile --context docker/ci-python --size-class ci_toolchain` builds and scans. Its structure-test fallback cannot see a worktree path on Docker Desktop; run the pinned container-structure-test 1.22.1 image with the config copied under `~/.cache/pydevops-local`.
- Private `docs/guardrails` is not initialized in default checkout; High floors
  load from vendored `scripts/python.profile.thresholds.yml` (fail closed on
  missing keys). Missing checkout without a vendored copy warns loudly and uses
  baked-in High floors.
- Do not add a `ci-python` job container without new measurement justifying it.
- **Ruff 0.16** default rule set is ~413 rules. Do not drop
  `[tool.ruff.lint] select` until a dedicated cleanup PR enables 0.16 rules
  incrementally.
- **Zizmor** `self-repository` is ignored in `.github/config/zizmor.yml`, so a
  `uses: ./` call needs no inline ignore comment. The suppression diff
  rejects an inline ignore without a deviation.
- Maintainer CI is **push + pull_request + workflow_dispatch** on `devops-ci.yml`
  and Thursday cron on `devops-scheduled.yml` (PDO-WF-001).
- Self-CI Radon CC cap is **5** on `scripts/quality_gates`, stricter than High floor 8; the rest of `scripts/` and `src/` uses the profile floors (CC 8, MI above 40) through `scripts/radon_authored.py`. No deviation.
- Self-CI gates every authored module (PDO-SELFGATE-001): `scripts/coverage_modules.py` checks statement and branch coverage of each module from the pytest JSON report (branch coverage is on in `[tool.coverage.run]`), `radon_authored.py` checks CC and MI, `mypy` runs with `strict = true`, and `ruff format --check` must pass. `scripts/vendored_modules.txt` is the one list of vendored scaffold copies (`check_suppressions.py`, `suppression_*.py`, `lint-doc-links.py`, `validate-yaml.py`). They are left out of coverage, mutation, radon, mypy and the format check, and are owned upstream. A new module over CC 8 or under MI 40 is split, not excluded.
- **Dependabot private git:** `registries: github-private` is on
  `github-actions`, `uv`, `npm`, and `pre-commit`. The updater clones with
  `--recurse-submodules`. Do not attach it to pip. After the registry was
  added, the jscpd job cloned the private submodules and still got HTTP 400
  `invalid or unauthorized changes` opening the 5.2.0 → 5.3.2 pull request.
  That pin is now 5.3.2 in-tree. 5.3.3 stays inside the 7-day cooldown.
- Run the commondevops caller harness on the release branch before the tag. The local runner leaves out jobs with harden-runner and the harness `github_only` cases, so 4.0.0 shipped a `python-release.yml` step that ran in the caller's `working_directory` before the checkout (fixed in 4.0.1, `tests/test_steps_before_checkout.py`).
- The Dependabot npm job for `.github/dependencies/jscpd` failed with HTTP 400 `invalid or unauthorized changes` on the 5.3.2 to 5.4.3 update. 4.0.2 bumps both jscpd pins to 5.4.3 by hand; the structure test checks the version. Watch the next run (5.4.4 leaves the cooldown on 2026-12-24); PDO-JSCPDBUMP-001 stays open until it succeeds or is reported.
- Do not re-add Dependabot `docker` for `.github/dependencies/gitleaks` — the
  real pin is `version.txt` + checksum; docker 400'd.
- `dorny/paths-filter` on `devops-ci.yml` needs `fetch-depth: 0` (shallow checkout
  plus `persist-credentials: false` cannot fetch `github.event.before`).
- Git tags are unprefixed SemVer (`2.1.1`). Publish/release gates reject `v2.1.1`.
- Do not set `uv` `exclude-newer = "7 days"` until pinned wheels (ruff 0.16.7)
  are older than seven days; use `# nosemgrep` on `[tool.uv]` instead.
- `.semgrepignore` excludes submodule trees so `common-secrets-sast` `--config auto`
  does not flag companion-repo Dependabot.

*Last updated: 2026-12-23 — 4.1.0: database for python-mutation, shared end-of-life watch, Dependabot reads composite actions, commondevops v6.33.0; next: jscpd 5.4.4 (PDO-JSCPDBUMP-001), SC-TRIAGE-001 by 2027-01-05.*

## Suggested next work

0. PDO-TOOLS-001-T5 (`type_checker`, basedpyright) is parked until guardrails GR-PYMEASURE-001 (pirlruc/guardrails#892) names the measures basedpyright stands in for. The mypy type-coverage and imprecision rows apply at every tier, not only High, and basedpyright reports neither, so offering it now lowers a gate. The design (own uv group, `basedpyright_report.py`, a smoke job) needs no image change when it resumes.
1. The documentation repositories replace their copied gates, floors, audit and mutation scripts with `python-scripts.yml` (one adoption issue each). The harness takes one pass/fail pair per workflow, so it covers the gates mode; `devops-scheduled.yml` covers the scheduled mode on the fixture.
2. `python-mutation.yml` takes the Compose inputs of `python-quality.yml` (PDO-MUTDB-001). Callers with a database can drop their own mutation job.
3. The ci-python structure test checks vulture, the jscpd version (4.0.2) and one id-1000 account entry (3.18.0).
4. Callers move to the newest release (PYDEVOPS-001 is filed in the twelve callers and names 3.15.0). 4.0.0 is stricter: ruff format gate, caller ruff selection kept, strict mypy by default. `devops_ref` must be a full SHA or an `X.Y.Z` tag. Do not cut a second GitHub Release for the digest write-back. Do not move `3.2.3` through `3.3.0`.
5. braces `GHSA-vfj7-8cjw-p6xm` is ignored through 2027-01-31. There is no
   upstream fix in jscpd 4.0.5 / braces 3.0.3.
6. PyPI publish stays `workflow_dispatch`.
7. PDO-PRIV-001 is done. The four `ghcr.io/pirlruc` jobs in `python-quality.yml`
   set `packages: read` and `container.credentials`.
8. PDO-VENV-001: `python-quality` static analysis scans `.venv` and hits the 45 minute job limit. Exclude it in `scripts/ci_run_quality.sh` before callers switch off the host gate.
9. Hub Overview for `pirlruc/ci-python` is `workflow_dispatch` on
   `.github/workflows/hub-description.yml`. It calls
   [container-hub-description](https://github.com/pirlruc/containerdevops/blob/6.3.0/.github/workflows/container-hub-description.yml)
   and does not republish the image.

## Major themes (quality gates)

Central evaluation remains **`python -m scripts.quality_gates`**. High floors load from
`docs/guardrails/python/profile.thresholds.yml` or vendored `scripts/python.profile.thresholds.yml`.

Wave 5: commondevops **5.1.2** (`b3c462be…`). `ci-scripts` and `python-quality.yml` stay in-repo.

## Recent history

- 2026-12-22: **3.17.0**: `python-scripts.yml` with a gates mode (`scripts_floors.py`) and a scheduled mode (pip-audit, `python_scripts_mutation.sh`), `fixtures/flat`; commondevops v6.30.0 and containerdevops 6.25.0 pins; `image-guard` in the required job; the `ci-python` registry sweep in list mode.
- 2026-12-22: **3.16.0** accepts `devops_ref` only as a full commit SHA or a release tag in the three reusables that hold secrets (CI-034, PDO-REFGUARD-001). No image publish.
- 2026-12-22: **3.15.0** adds `python-package.yml`: hash-locked build backend (`build_constraints` required), `scripts/package_check.py` (one wheel and one sdist, `twine check --strict`, versions), a clean-venv install without unhashed dependencies (`runtime_requirements`), and one artifact. Harness cases pass and fail as expected.
- 2026-12-22: **3.14.1** writes back the ci-python 3.14.0 digests and moves `common-supply-chain` to the ci-supply-chain digest of commondevops v6.29.0.
- 2026-12-22: **3.14.0**: mutation floor from the caller profile (PDO-MUT-001), root Gitleaks settings (PDO-SECRETS-001), pylint test paths (PDO-LINT-001), `vulture_deptry_gate` and `hypothesis_profile` inputs, `python-mutation.yml`, and the scheduled mutmut job repaired (mutmut 3.10.0 in the `mutation` group of `uv.lock`). Local CI runs the Radon caps of the scripts job.
- 2026-12-22: **3.13.0** and **3.13.1**: ci-python through the containerdevops pipeline with uv in both variants; digests written back and `verify_signature` on the rescans.
- 2026-12-21: **3.12.0**: guardrails and scaffold 1.23.0, commondevops v6.29.0, `ops-repo-ci`, the required job, the security orchestrator, and the caller harness cases.
- 2026-11-23: **3.10.0** pins guardrails 1.17.0, scaffold 1.14.0, and containerdevops 6.7.0. ci-python sets OCI title and description. The shield job does not request `security-events: write`.
- 2026-11-22: 3.9.0 drops the tag release job from `python-quality.yml`. Ruff check extends the project config. The support list includes 3.14. Callers grant `contents: read`.
- 2026-11-22: `feature-python-callers` adds `container_username`, `container_token`, and `python_versions` on `python-quality.yml`, plus `python-codeql.yml` and `scripts/check-consumer-quality.sh`. Callers outside this account pass `GHCR_READ_TOKEN`. Coverage is still read from `python_version`.
- 2026-11-21: Test Compose reaches the runner through `host.docker.internal` and, when the image has no Docker CLI, Compose 2.32.4. `--network host` stays rejected. 3.7.2 stays the host-gateway tag until this client install is released.
- 2026-10-31: **3.3.10** runs the quality consolidator and the PR comment as modules so `scripts` stays importable. **3.3.9** reads pip-audit 2.10's dependencies object and pins `pypa/gh-action-pypi-publish` v1.14.3. No image republish. Do not move 3.3.1 through 3.3.9.
- 2026-10-28: Release **3.3.0** (`24a1b50`, pull request 241) published `ci-python` (<https://github.com/pirlruc/pydevops/actions/runs/40761650692>). **3.3.1** records the Debian and Alpine index and linux/amd64 manifests in Hub, GHCR, and `python-quality.yml`. No second publish. Mutmut `source_paths` is `scripts/`, excluding `scripts/lint-doc-links.py` and `scripts/validate-yaml.py`. Score 87.46% (4448 killed, 638 survived). The 85% gate stayed.
- 2026-10-28: `feature-mutmut-restore` adds exact-value tests for `scripts/` (`tests/test_exact_gate_rows.py`, `tests/test_exact_cli_outputs.py`). Local mutmut on `source_paths = ["scripts"]` scored 87.46% (4448 killed, 638 survived). The 85% gate is unchanged. Merged as pull request 241.
- 2026-10-28: PR 239 merged as `8abeabd`. The Alpine pip lock pins msgpack 1.2.3. Scheduled run <https://github.com/pirlruc/pydevops/actions/runs/40682682559> on that commit succeeded, including supply-chain and mutmut. Do not dispatch it again unless a new finding lands. The image is not republished. Tags `3.2.3` and `3.2.10` stay. The mutmut gate stays 85%.
- 2026-10-28: PR 238 merged as `52d8b22`. ci-python pip locks pin filelock 4.2.4. Scheduled run <https://github.com/pirlruc/pydevops/actions/runs/40681089801> on that commit cleared trivy and grant. Grype still failed on msgpack 1.2.2 in `requirements-alpine.txt` (GHSA-j586-36cw-2gc2, fixed in 1.2.3). The Alpine lock now pins 1.2.3. The image is not republished.
- 2026-10-28: PR 237 merged as `37cb98f`. Dependabot scaffold and doc verify pass `DEPENDABOT_GITHUB_TOKEN`. virtualenv is 21.14.13 (`exclude-newer-package` through 2026-10-23; drop after 2026-10-30). jscpd 5.3.2 drops spark-md5. commondevops pin is `71bdc68`. Scheduled run <https://github.com/pirlruc/pydevops/actions/runs/40678919180> cleared grant and `uv.lock`. It still failed on filelock 4.0.9 in `docker/ci-python/requirements.txt` (CVE-2026-112940, fixed in 4.2.1). The follow-up pins 4.2.4 in both pip locks. Tags `3.2.3` and `3.2.10` stay. The mutmut gate stays 85%. No image republish.
- 2026-10-28: uv security updates are one Dependabot group (`uv-security`, `applies-to: security-updates`). Version updates stay in `all-dependencies`. Pull requests 225 (filelock 4.2.1, `c44cdf5`), 221 (msgpack 1.2.3, `94870e2`), 222 (certifi 2026.10.18, `461c546`), and 224 (pylint 4.0.9, `2d2cee9`) are merged. 224 also syncs `.github/dependencies/quality-tools/requirements.txt`, which the scripts job regenerates from `pyproject.toml`.
- 2026-10-28: commondevops callers pin 5.5.3 (`c8ab717`). `scripts_ref` matches, so a `devops-scheduled.yml` dispatch no longer shares one concurrency group across those reusables. Job containers pass the 5.5.0 linux/amd64 manifests (`ci-lint` `4d96a023…`, `ci-supply-chain` Debian `b43eb3a9…`) and do not forward `checkout_token`. That PAT is the registry password and cannot see the package. `github.token` can. The mutmut gate stays 85%. Do not move `3.2.3` or `3.2.10`. No image republish.
- 2026-10-28: **3.2.10** on `14c6499` (PR 232). Mutmut `source_paths` is the eight modules at or above 85% on the 3.2.7 run. The gate stays 85%. Dispatch <https://github.com/pirlruc/pydevops/actions/runs/40617845190> scored 91.75% (278 killed, 25 survived). Supply-chain, workflow lint, and secrets-sast were cancelled by the `4a7c8c43` dispatch concurrency group before any step ran. The README `uses:` example is `@3.2.9`. Do not move `3.2.3` through `3.2.10`.
- 2026-10-28: **3.2.4** through **3.2.9**. Mutmut `source_paths` was `scripts`. pytest 9 needs the `_nodeid` alias. The 3.2.7 dispatch scored 67.87% (gate 85%). The quality job image stays on the pullable digest; ci-lint 5.5.0 is private. commondevops callers stay at `4a7c8c43`. Do not move `3.2.3` through `3.2.9`.
- 2026-10-24: **3.2.3** on `9c52f4aa` (PR 218). Mutmut 3.8 uses a real `[tool.mutmut]` list. No GitHub Release. No 3.3.0. `ci-python` was not republished. Do not move `3.2.3`.

- 2026-10-02: measured apt+syft+grype at 12s, excluding Node, uv, and twelve
  quality CLIs installed three times per `python-quality` run. Added
  `ci-python` Debian and Alpine. Published to GHCR at 3.1.0. Docker Hub
  has no `ci-python` repository yet.
- 2026-09-30: guardrails **1.8.0** / scaffold **1.7.0**. Methodology decision
  links cite **1.6.0** (no methodologies submodule). Synced scaffold templates.
  Token-free `pins` still runs on Dependabot pull requests (CI-024).
  `github-private` now covers `uv`, `npm`, and `pre-commit` too.

- 2026-10-02: PDO-IMG-001 records the 12s measurement. Hub and GHCR docs
  and a Dependabot docker entry are in. `python-quality` has timeouts and
  concurrency. Scheduled secrets-sast and supply-chain are wired. zizmor
  is hash-pin. harden-runner stays in audit mode: no private-repo run
  showed it blocking egress, so no allowlist was added. Quality jobs use
  the GHCR image from 3.1.1. dast stays on the host.

- 2026-10-23: **3.2.2** — guardrails 1.13.1. Hub Overview push when `docs/docker-hub.md` changes. Tag only. No GitHub Release.
- 2026-10-23: Hub Overview dispatch for `ci-python`. It does not republish the image.
- 2026-10-23: scheduled token audit pins commondevops **5.4.1** and checks the
  three read PATs this repo has. It does not pass `SCORECARD_TOKEN`.
  Confirm those expiries before Thursday 06:17 UTC.
- 2026-10-23: PDO-PRIV-001 is done. The credential blocks were already on
  the four job containers. The manifest close does not change the workflows.
- 2026-10-23: **3.2.0** pins guardrails 1.12.0, scaffold 1.10.0,
  commondevops 5.4.1, and containerdevops 6.3.0. braces GHSA-vfj7-8cjw-p6xm
  is ignored until 2027-01-31.

*Last updated: 2026-12-22 — 3.12.0. Guardrails and scaffold 1.23.0, commondevops v6.29.0, required job, fixture smoke and harness cases, concurrency groups without the run id, full hash locks.*

*Last updated: 2026-12-20 — `docs/issues.yml` now lists PDO-LINT-001 and PDO-SECRETS-001 (#319, #329), which existed only on GitHub. They are proposals and are not implemented.*

*Last updated: 2026-12-18 — PDO-MUT-001 and PDO-CAP-001 are open proposals. They are not implemented.*

*Last updated: 2026-11-24 — A current-DHI rebuild of ci-python still fails the library scan. pip vendors setuptools 70.3.0, and syft and grype still contain golang.org/x/crypto v0.58.0.*

*Last updated: 2026-11-24 — 3.10.1. The published ci-python 3.10.0 library rescan fails on fixable CVEs. Posture uploads are non-blocking.*

*Last updated: 2026-11-23 — 3.10.0. Guardrails 1.17.0. Scaffold 1.14.0. containerdevops 6.7.0.*

*Last updated: 2026-11-22 — 3.9.0. Quality no longer creates a release. Ruff extends the project config. 3.14 is supported.*

*Last updated: 2026-11-22 — quality bundle skips vendored scripts; line-precision ceiling is 25%.*

*Last updated: 2026-11-13 — 3.6.0. Bandit reads [tool.bandit]. license_deny_list defaults to the org list. python-release.yml builds and attests. PyPI stays in the caller.*

*Last updated: 2026-11-01 (README example pins 3.3.10).*

*Last updated: 2026-11-07 — 3.5.0. commondevops 6.1.0. containerdevops 6.5.0. CI-032 and REL-PUB-004 retired. Image releases append digests.*

*Last updated: 2026-11-07 — 3.4.0 branch. Guardrails 1.15.0. Scaffold 1.12.0. commondevops 6.0.1. ubuntu-24.04.*

*Last updated: 2026-11-07 — Scorecard Code-Review, Fuzzing, and CII-Best-Practices stay open. See docs/scorecard-open-checks.md.*

*Last updated: 2026-12-22 — 3.16.0 devops_ref guard; next: T5 decision, then PDO-SCRIPTS-001 as `python-scripts.yml`.*

*Last updated: 2026-12-22 — 3.17.0: `python-scripts.yml` gates and scheduled modes, commondevops v6.30.0, containerdevops 6.25.0, image guard; next: caller adoption of `python-scripts.yml`.*

*Last updated: 2026-12-22 — 3.18.0: commondevops v6.31.0, containerdevops 6.26.0, `check_rescan_parity`, ci-python user looked up by id; next: 3.18.1 digest write-back, then 4.0.0 gate fixes (PDO-GATEREAD-001, PDO-SELFGATE-001).*

*Last updated: 2026-12-22 — PDO-SELFGATE-001: self-CI gates per-module coverage, radon on all authored modules, mypy strict and ruff format.*

*Last updated: 2026-12-22 — 4.0.0: `python-release.yml` needs `build_constraints`, `devops_repository`, `devops_ref`; quality reads `ruff format`, `extend-select`, `typecheck_strict` true; self-CI per-module CC/MI and coverage, strict mypy; ci-python stays at 3.18.0 (no image change); next: caller adoption via the PYDEVOPS-001 Epics, scheduled mutation run after the module splits.*

*Last updated: 2026-12-22 — 4.0.1: `python-release.yml` resolves the DevOps checkout in the workspace root; next: PDO-JSCPDBUMP-001, caller adoption of 4.0.x, scheduled mutation run after the module splits.*

*Last updated: 2026-12-23 — 4.0.3: ci-python 4.0.2 digests written back (jscpd 5.4.3); next: watch the Dependabot jscpd run (PDO-JSCPDBUMP-001), CMN push-retry issue for GHCR `unknown blob`.*
