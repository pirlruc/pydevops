# Workflows reference

Workflows are split by audience; see also
[`.github/workflows/README.md`](../.github/workflows/README.md).

______________________________________________________________________

## Application repositories (consumers)

These workflows are intended to be referenced from **your app** repo via
`uses: pirlruc/pydevops/.github/workflows/…@vX.Y.Z` (pin the workflow definition to a tag or SHA you
trust). **`devops_repository`** and **`devops_ref`** are required for every caller except
`pirlruc/pydevops` itself, and they must equal the `uses:` pin (CI-034).
`github.workflow_ref` is the caller workflow, not this file. A repository whose
`pyproject.toml` is not an installable app sets `installable_app: false`: package
install, mypy, and coverage floors are skipped. Protobuf generation and extra
services such as Postgres stay on the caller. When
`docs/guardrails/python/profile.thresholds.yml` is in the app checkout, coverage,
complexity, maintainability, and docstring floors come from that file; a missing
key fails closed, and so does a floor looser than the org one without a deviation (see
**Deny list and capped values**). If the file is absent, the strictness enum is the fallback.
Semgrep error-level findings fail Medium and High (PY-SEC-002). A repository of
flat scripts with no package calls [`python-scripts.yml`](#python-scriptsyml)
instead of `python-quality`. The caller job must grant the permission union in
[`examples/call-python-quality.yml`](../examples/call-python-quality.yml) (CI-031).

### `python-quality.yml`

**Purpose:** Central Quality-as-a-Service pipeline: multi-job gated CI (shield, static, supply
chain, tests, reporting), optional DAST, and (on same-repo pull requests) a PR comment.
GitHub Releases are `python-release.yml`.

#### GitHub limitation (dynamic `uses:` vs dynamic checkout)

GitHub does **not** allow the **`uses:`** line of a **reusable workflow** call to be a full
expression like `${{ inputs.foo }}/.github/workflows/bar.yml@${{ inputs.ref }}`. Callers pin a
**literal** `uses: pirlruc/pydevops/.github/workflows/python-quality.yml@vX.Y.Z`. The
**`devops-coordinates`** job checks out **`.devops`** from
**`devops_repository`** and **`devops_ref`**. Those inputs are required outside this
repo and must match the `uses:` pin. Do not parse `github.workflow_ref`.

#### How the pipeline is structured (jobs and composites)

Jobs run on **separate runners**; phase outputs are merged in the reporting job from uploaded
artifacts. Composites under `.github/actions/` stay the unit of reuse
(`./.devops/.github/actions/…`).

| Job                      | Role                                                                                                           | Composites / tools (high level)                                                                                                                                                                                                                                                                         |
| ------------------------ | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **devops-coordinates**   | Resolve **`.devops`** checkout                                                                                 | Requires `devops_repository` and `devops_ref` outside this repo (CI-034); no app checkout                                                                                                                                                                                                               |
| **quality-shield**       | Shield — stop leaks early                                                                                      | `qa-secrets-sast`: **Gitleaks** (fail on finding), **Semgrep** SARIF (`continue-on-error` on scan); **High**: `python -m scripts.quality_gates --semgrep-shield-only` (0 SARIF **error**-level results, ≤ 5 **warning**-level)                                                                          |
| **quality-static**       | Gatekeeper — static                                                                                            | `setup-uv-python`, `qa-app-install-and-ruff`, `qa-run-quality-phase` (`static`)                                                                                                                                                                                                                    |
| **quality-supply-chain** | SBOM / vuln / deps (parallel with static after shield)                                                         | Same setup + install, `qa-run-quality-phase` (`security`)                                                                                                                                                                                                                                           |
| **quality-test**         | Tests (after static), one leg per `python_versions` entry                                                     | Same setup + install, `qa-run-quality-phase` (`test`). The report reads `quality-test-<python_version>`                                                                                                                              |
| **quality-report**       | Merge artifacts, **license** gate, full **`scripts.quality_gates`**, consolidate, bundle + PR comment artifact | `if: always()` on the job; final step fails the job if license or gates failed (after uploads)                                                                                                                                                                                                          |
| **pr-quality-comment**   | Post PR summary                                                                                                | Downloads comment artifact                                                                                                                                                                                                                                                                              |
| **quality-dast**         | Optional ZAP + Locust                                                                                          | After tests when `enable_dast`; **`zaproxy/action-baseline`** runs the [OWASP ZAP](https://www.zaproxy.org/) **baseline** scan (passive checks against `dast_target_url` with the repo’s `.zap/rules.tsv` if present). Locust load smoke reads **`.github/dependencies/dast-python/requirements.txt`**. |

The shell driver `scripts/ci_run_quality.sh` honors **`QUALITY_PHASES`** per composite call
(`static`, `security`, or `test`).

**Mutation testing (Mutmut)** for **this** DevOps repo runs in
[`devops-scheduled.yml`](../.github/workflows/devops-scheduled.yml), not in the app `python-quality`
pipeline.

### Triggers

- `workflow_call` — primary entry point for app repositories.
- `workflow_dispatch` — manual runs (self-test / debugging).

GitHub Releases are **`python-release.yml`**, not this workflow. A caller grants
`contents: read` here. The release workflow is the job that needs `contents: write`.

**`workflow_call` outputs**

| Output         | Meaning                                                                                                                                     |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `gates_passed` | `"true"` when license enforcement and full `scripts.quality_gates` succeeded in **quality-report** (string booleans as emitted by the job). |

**`GITHUB_TOKEN` scopes (by job)**

| Job | `contents` | `packages` | `actions` | `pull-requests` |
| --- | --- | --- | --- | --- |
| `devops-coordinates` | — | — | — | — |
| `quality-shield`, `quality-static`, `quality-supply-chain`, `quality-test` | read | read | — | — |
| `quality-report`, `quality-dast` | read | — | — | — |
| `pr-quality-comment` | read | — | read | write |

- **`devops-coordinates`** — `permissions: {}`. It resolves `devops_repository` and the
  Python versions from the inputs, with no checkout and no API call.
- **`packages: read`** — pull the private ci-python and ci-lint images.
- Artifact upload, download, and the uv cache use the runtime token, so no job requests
  `actions: write` (CI-025). Nothing is uploaded to code scanning, so no job requests
  `security-events`.
- **`pull-requests: write`** — post the summary comment (same-repo PRs only; fork PRs skip).

**Inputs (`workflow_call`)**

| Input                 | Type    | Required | Default                 | Notes                                                                                                                                                                                                                    |
| --------------------- | ------- | -------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `devops_repository`   | string  | yes      | *(empty)*               | DevOps `owner/name`. Required unless the caller is `pirlruc/pydevops`. Must match the `uses:` pin.                                                                                                                       |
| `devops_ref`          | string  | yes      | *(empty)*               | DevOps ref. Required unless the caller is `pirlruc/pydevops`. Must match the `uses:` pin.                                                                                                                               |
| `strictness_level`    | string  | no       | `Medium`                | `Low` \| `Medium` \| `High` — see **Strictness tiers** below                                                                                                                                                             |
| `docstring_format`    | string  | no       | `Google`                | `Google` \| `Numpy` \| `Pep257` — Ruff pydocstyle convention matches the name; **Pep257** uses pydoclint `--style=sphinx` (pydoclint has no pep257 mode; Google/NumPy section layouts conflict with pep257-focused Ruff) |
| `enable_dast`         | boolean | no       | `false`                 | Runs ZAP + Locust job after quality                                                                                                                                                                                      |
| `license_deny_list`   | string  | no       | org SC-LIC-001 list     | JSON array of SPDX ids, each matched as a whole id. Default names AGPL-3.0, SSPL-1.0, BUSL-1.1, Commons-Clause, and CC-BY-NC. Adding entries is free; dropping an org entry needs a deviation, see **Deny list and capped values** below |
| `license_own_package` | string  | no       | empty                   | Exact name of the caller's own package in the SBOM, which the license gate leaves out (SC-LIC-004, SC-LIC-005). A name that is not in the SBOM fails; a pattern or a list is refused |
| `working_directory`   | string  | no       | `.`                     | App subdirectory with `pyproject.toml` / package                                                                                                                                                                         |
| `python_version`      | string  | no       | `3.13`                  | Install and static-analysis interpreter. Also the test leg whose coverage the report reads                                                                                                                               |
| `python_versions`     | string  | no       | `["3.13"]`              | JSON array of extra test interpreters, each `3.N`. `python_version` is added when it is missing                                                                                                                          |
| `container_user`      | string  | no       | `1001:1001`             | Numeric uid, or uid:gid, of the job containers: the account of the runner. Root is refused, see **Job container user** |
| `runs_on`             | string  | no       | `"ubuntu-24.04"`        | JSON value for `runs-on`, see **Runner of a job** |
| `container_username`  | string  | no       | empty                   | Registry user for `container_token`. Empty uses `github.actor`. Set `pirlruc` when the caller is another account                                                                                                         |
| `app_install_command` | string  | no       | *(see workflow)*        | Shell to install app deps; empty skips for `workflow_call` path                                                                                                                                                          |
| `uv_workspace`        | boolean | no       | `false`                 | When true, install with `uv sync --all-packages --all-extras --frozen`                                                                                                                                                   |
| `test_compose_file`   | string  | no       | empty                   | Compose file started before tests. Mounts the runner Docker socket and uses the host network only when set                                                                                                              |
| `test_compose_services` | string | no      | empty                   | Space-separated service names. Empty starts every service in the file                                                                                                                                                    |
| `generated_paths`     | string  | no       | empty                   | Generated trees separated by commas, spaces, or line breaks, relative to `working_directory`. Ruff, pylint, mypy, radon, pydoclint, interrogate, and bandit skip them. Hand-written code is not a generated path. The top-level `scripts` directory is already skipped; a package named `scripts` is scanned. |
| `vulture_deptry_gate` | boolean | no      | `false`                 | Fail on dead code (vulture) and on an unused, missing, or transitive dependency (deptry) (PY-QUAL-003). `[tool.vulture]` and `[tool.deptry]` in `pyproject.toml` configure them. A missing report fails closed. Needs a ci-python image from 3.14.0, which pydevops 3.14.1 pins. |
| `hypothesis_profile`  | string  | no       | empty                   | Hypothesis profile for pytest (`--hypothesis-profile`). It must be registered in `tests/conftest.py` with `derandomize=True`, or the gate fails (PY-TEST-004). |
| `typecheck_strict`    | boolean | no       | `true`                  | Pass `--strict` to mypy (PY-RUN-005). The default was `false` before 3.19.0. Set `false` only for a recorded deviation. The exit code is always blocking (PDO-STRICT-001). |
| `license_allow_list`  | string  | no       | `[]`                    | JSON array of SPDX allow-list patterns (SC-LIC-001). A license that matches none fails. Empty keeps the deny list only. |
| `concurrency_suffix`  | string  | no       | empty                   | Tells apart two calls for one directory and Python version in one caller run (CI-058). It is part of the concurrency group, and of every artifact name after `/` and other characters are replaced by `-`. |
| `docker_compose_file` | string  | no       | `docker-compose.yml`    | Used when `enable_dast` is true                                                                                                                                                                                          |
| `dast_target_url`     | string  | no       | `http://localhost:8080` | ZAP / Locust target                                                                                                                                                                                                      |

### Secrets

| Secret       | Required | Purpose                                                                                                                                                                                              |
| ------------ | -------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `caller_pat` | No       | Optional caller PAT for PR comments (e.g. forks / bots). If omitted, `github.token` is used. (Do not use the name `github_token` for this mapping — GitHub reserves it for `workflow_call` secrets.) |
| `checkout_token` | No    | PAT with `contents:read` on this repo when the caller cannot read it. |
| `container_token` | No   | Token that can pull private `ci-python` and `ci-lint`. Empty uses `GITHUB_TOKEN`, which works for a caller that already has package access. |

#### Strictness tiers (`strictness_level`)

Gates are evaluated in `scripts/quality_gates` from CI artifacts. **Docstring coverage** (from
**Interrogate**, `interrogate.txt`) is checked against tier-specific minimums when `interrogate.txt`
is present. **High** strictness also fails closed if `interrogate.txt` is missing or unparsable;
**Low** and **Medium** skip the docstring coverage gate when that artifact is absent.

| Tier       | Docstring coverage (min) | Docstring issue rate (pydoclint / KLoC comments, max) | Notes                                                                                                                                                                                                                                                                                                                                               |
| ---------- | ------------------------ | ----------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Low**    | ≥ 70%                    | ≤ 8.0                                                 | Relaxed defaults for legacy codebases                                                                                                                                                                                                                                                                                                               |
| **Medium** | ≥ 85%                    | ≤ 5.0                                                 | Default for most callers                                                                                                                                                                                                                                                                                                                            |
| **High**   | **≥ org doc_coverage**   | ≤ 2.0                                                 | High equals `docs/guardrails/python/profile.thresholds.yml` (statement/branch, max/avg CC, min/avg MI, doc coverage) when present. Also: Pylint ≥ 9.5; Semgrep 0 errors / ≤ 5 warnings; `HIGH_REQUIRED_FILES` must exist. Callers below High that claim org compliance need a deviation. |

Other numeric thresholds (coverage %, Pylint, Radon CC/MI, duplication, issues/KLoC,
vulnerabilities) are defined alongside these in the same `Thresholds` table in code.

Statement and branch coverage measure `src` when the working directory has one, and `.` otherwise.
A module under `src` that no test imports counts as missed.

#### Deny list and capped values

The type-coverage minimum, the imprecision cap, the Any-density cap and the high-vulnerability
cap of High are `type_coverage_min`, `imprecision_lt_percent`, `any_exprs_per_kloc_lt` and
`vuln_high_max` of the pinned Python profile (95, under 25%, under 1 per 1K SLOC, and 0). A
caller profile that holds one of these keys sets that value on any tier, so Low and Medium
callers with a full org profile get the org caps. A profile without the key keeps the tier.

The coverage, complexity, maintainability and docstring floors of a caller profile are
`statement_coverage`, `branch_coverage`, `doc_coverage`, `max_cyclomatic_complexity`,
`avg_cyclomatic_complexity`, `min_maintainability_index` and `avg_maintainability_index`. The
profile of [`python-scripts.yml`](#python-scriptsyml) follows the same rule. A stricter value
needs no record.

A value looser than the org profile, and a `license_deny_list` that drops an org entry, fail
unless `docs/guardrail-deviations.yml` of the caller records them. The entry has `key` (the
profile key, such as `license_deny_list` or `any_exprs_per_kloc_lt`), `repo_value` (the value,
or the shortest list the caller may pass), `approved_by`, and a `review` date that has not
passed. A deny entry that is broader than an org entry (`BUSL` for `BUSL-1.1`) covers it.

#### License gate and the commondevops gate

Deny entries and `license_own_package` behave as in `scripts/license_gate.py` of commondevops
v6.36.1 (`tests/test_license_parity.py` holds its verdicts). This repository keeps its own copy
because that gate has no `license_allow_list` check, and no deviation check for a deny list that
drops an org entry.

Pylint scans the working directory with `src` and `tests` (when present) on `PYTHONPATH`, the
way pytest finds them, so `import conftest` in a test is not an import error. Pylint walks the
tree itself, so `[tool.pylint.main] ignore` and `ignore-patterns` in the caller's
`pyproject.toml` exclude migrations and other files; list them there, or in `generated_paths`
when the tree is generated (PDO-LINT-001).

The secrets scan covers the whole repository. It reads `.gitleaks.toml` from `working_directory`
when that file exists, and otherwise the one in the repository root; with neither it uses the
Gitleaks built-in rules. The job log names the file in use. No symbolic link between the two
places is needed (PDO-SECRETS-001).

The **`Evaluate configured quality gates`** step (`python -m scripts.quality_gates`) is the **only**
enforcement of aggregate vulnerability counts from **pip-audit** and **Grype** JSON artifacts; tier
limits (for example Low allows up to two high-severity findings) come from that table. Do not add a
separate Grype CLI `--fail-on` step in the same job, or it would override those thresholds.

**Cross-job cache:** Static, supply-chain, and test jobs restore **`~/.cache/uv`** via
**`actions/cache`** so repeated `uv` work stays warm across parallel jobs.

### Caller configuration

Use an explicit `secrets:` map (`caller_pat` is optional). `secrets: inherit` would pass
every caller secret into the reusable workflow.

#### Caller permissions

Callers should **not** grant broad default scopes. Recommended wrapper:

```yaml
permissions: {}

jobs:
  python-quality:
    uses: pirlruc/pydevops/.github/workflows/python-quality.yml@5.0.1
    with: { ... }
    secrets:
      caller_pat: ${{ secrets.caller_pat }}
```

The reusable workflow’s jobs then add only the scopes listed above. If your organization enforces a
maximum token policy, ensure it allows at least those scopes for the jobs that run.

______________________________________________________________________

## `python-codeql.yml`

CodeQL analysis of a caller's Python code. It uploads SARIF when it runs.

| Input | Type | Required | Default | Notes |
| --- | --- | --- | --- | --- |
| `working_directory` | string | no | `.` | Directory that contains the Python sources |
| `queries` | string | no | `security-extended` | CodeQL query suite |
| `run_codeql` | boolean | no | `true` | A private repository without code scanning sets this `false`, and the job is skipped |

## `python-mutation.yml`

Scheduled mutation testing for a caller (PY-TEST-005). Call it from a `schedule` or
`workflow_dispatch` workflow, never from `pull_request`: the score is not a pull-request gate.

- mutmut runs from the project environment (`uv sync --locked --all-groups --all-extras`), because
  it runs the tests in-process. List `mutmut` in a dependency group of `pyproject.toml` and
  `uv.lock`; without it the job fails with that message. `[tool.mutmut]` selects the code.
- The floor is `mutation_score_min` in `profile` (default
  `docs/guardrails/python/profile.thresholds.yml`, relative to `working_directory`). A missing
  file or key fails. `min_score` can only raise it.
- The output `mutation_score` is the score in percent, and the stats file is uploaded as
  `mutmut-results`.
- Inputs: `devops_repository` and `devops_ref` (CI-034, as for `python-quality.yml`),
  `working_directory`, `python_version`, `profile`, `min_score`, `timeout_minutes` (default 60, CI-003),
  `concurrency_suffix`. The job needs `contents: read`.
- `test_compose_file` and `test_compose_services` start the services that the tests need, as in
  `python-quality.yml`: the file is relative to `working_directory`, the services are healthy before
  mutmut starts, and they are removed at the end, also after a failure. The job runs on the runner,
  so the tests reach a published port on `127.0.0.1`. `fixtures/database` is a working example.

## `python-package.yml`

Builds the wheel and the source archive of a package, checks them, and uploads one artifact. The
upload to PyPI stays in the caller, because a reusable workflow cannot be the trusted publisher.

- The build runs `uv build --build-constraint <build_constraints> --require-hashes`, so the build
  backend comes from a hash-locked file (CI-039). Generate it with
  `uv pip compile --generate-hashes` from a one-line input such as `hatchling==1.29.0`. A missing
  file fails the job.
- The job fails when no file was built, when the metadata is invalid, or when the version of the
  package differs from the expected one (CI-035). On a tag, an empty `expected_version` means the
  tag name without a leading `v`. On another ref an empty value skips the comparison, and the step
  summary says so.
- The wheel is installed in a clean virtual environment without its dependencies, and the package is
  imported from outside the project directory. A package that needs its dependencies to import
  passes `runtime_requirements`, a hash-locked file that installs with `--require-hashes` first
  (CI-039). Nothing installs from the index without a hash.
- The artifact `python-package-dist` (with `-<concurrency_suffix>` when set) holds the wheel, the
  source archive, and a `.sha256` sidecar for each.

| Item | Value |
| --- | --- |
| Inputs | `devops_repository`, `devops_ref` (CI-034, as for `python-quality.yml`), `working_directory` (default `.`), `python_version` (default `3.13`), `expected_version`, `import_name`, `build_constraints` (required, relative to `working_directory`), `runtime_requirements` (relative to `working_directory`), `concurrency_suffix` |
| Secrets | `checkout_token` (optional, for a private DevOps checkout); `guardrails_token` (optional, checks out the submodule that holds `profile`) |
| Outputs | `artifact_name`, `version`, `wheel`, `sdist` |
| Permissions | Workflow `{}`; the job needs `contents: read` (CI-052) |

The caller publishes in its own job, which needs this call:

```yaml
permissions: {}

jobs:
  package:
    permissions:
      contents: read
    uses: pirlruc/pydevops/.github/workflows/python-package.yml@<tag>
    with:
      devops_repository: pirlruc/pydevops
      devops_ref: <tag>
      build_constraints: build-constraints.txt
      import_name: my_package

  publish:
    needs: package
    runs-on: ubuntu-24.04
    environment: pypi
    permissions:
      id-token: write
    steps:
      - uses: actions/download-artifact@3e5f45b2cfb9172054b4087a40e8e0b5a5461e7c # v8
        with:
          name: ${{ needs.package.outputs.artifact_name }}
          path: dist
      - run: rm -- dist/*.sha256
      - uses: pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3
```

## `python-scripts.yml`

The pull-request gates of a repository of flat scripts with no package: `scripts/*.py` with their
tests beside them, the tool configuration in the caller's `pyproject.toml`, and the gate tools in a
hash-locked requirements file (PDO-SCRIPTS-001). `python-quality.yml` needs an installable uv
project instead.

- The tools install from `locks` with `--require-hashes` into a fresh environment of
  `python_version`. The files hold the gate tools (ruff, mypy, interrogate, pydoclint, vulture,
  deptry, bandit, pytest, pytest-cov, radon) and whatever the tests import. An empty list fails.
- [`scripts/python_scripts_gates.sh`](../scripts/python_scripts_gates.sh) runs, in this order:
  ruff check and format, mypy, interrogate at `doc_coverage` and pydoclint on the authored
  modules, vulture at 60% confidence on the authored modules and deptry, bandit at medium
  severity, and pytest with branch coverage. Authored means every `*.py` in `scripts` except
  `test_*.py` and the paths in `exclude`.
- [`scripts/scripts_floors.py`](../scripts/scripts_floors.py) then checks each module that the
  coverage report names against `profile`: statement and branch coverage (PY-TEST-002), the
  complexity of each block and the average (PY-CPLX-001), and the maintainability index of each
  module and the average (PY-CPLX-002). `[tool.coverage.run]` `omit` is the only list of
  exclusions. An empty report, a report without branch data, a module that radon did not measure,
  and a `recorded_mi` entry for a module the report does not name all fail (CI-035). A floor of
  `profile` looser than the org one fails without a deviation (see **Deny list and capped
  values**).
- A local check runs the same script with the tools on `PATH` (CI-008):

  ```bash
  uv venv .gates && uv pip install --python .gates --require-hashes -r <lock>
  PATH="${PWD}/.gates/bin:${PATH}" DEVOPS=<pydevops checkout> \
    bash <pydevops checkout>/scripts/python_scripts_gates.sh
  ```

  [`fixtures/flat`](../fixtures/flat) is a complete caller.

`lint_folders` names more folders for the ruff check and the format check. With `audit: true` the
gates mode also runs the `pip-audit` step below.

`mode: scheduled` is for a `schedule` or `workflow_dispatch` caller, never a pull request, because
its result can change without a code change (CI-029):

- `pip-audit --disable-pip --require-hashes` runs on every file in `locks` (PY-SEC-004). A
  finding fails the job but does not stop the mutation step.
- [`scripts/python_scripts_mutation.sh`](../scripts/python_scripts_mutation.sh) stages the
  authored modules under `src/` and the `test_*.py`, `*_test.py` and `conftest.py` files under
  `tests/`, each at its path below `scripts`, in a temporary folder, because mutmut names a module after its path. `mutation_exclude` leaves out a
  module or test that mutmut cannot run, such as a module that the tests load by its file path.
  `also_copy` copies data that the tests read. The score must meet `mutation_score_min` in
  `profile` (PY-TEST-005), and `mutmut-cicd-stats.json` is uploaded as `python-scripts-mutmut`.
- The locks must include `pip-audit` and `mutmut`; without them the step fails with that message.
- A mutant in a module that no test runs counts as `no_tests`, not as survived, so the score does
  not see untested code. The gates mode fails that code on its coverage floor.

| Item | Value |
| --- | --- |
| Inputs | `mode` (`gates` or `scheduled`, default `gates`), `devops_repository`, `devops_ref` (CI-034, as for `python-quality.yml`), `working_directory` (default `.`), `scripts` (default `scripts`), `lint_folders` (one folder per line), `audit` (default `false`), `exclude`, `mutation_exclude`, `also_copy` (files or folders, one per line), `locks` (default `.github/dependencies/ci-python/requirements.txt`, one path per line), `profile` (default `docs/guardrails/python/profile.thresholds.yml`), `recorded_mi` (`PATH=VALUE` lines; a value below the profile needs a `docs/guardrail-deviations.yml` entry with key `min_maintainability_index` and a `repo_value` at or below it), `python_version` (default `3.13`), `concurrency_suffix` |
| Secrets | `checkout_token` (optional, for a private DevOps checkout); `guardrails_token` (optional, checks out the submodule that holds `profile`, and fails when it cannot) |
| Permissions | Workflow `{}`; the job needs `contents: read` (CI-052) |

```yaml
permissions: {}

jobs:
  python:
    permissions:
      contents: read
    uses: pirlruc/pydevops/.github/workflows/python-scripts.yml@<tag>
    with:
      devops_repository: pirlruc/pydevops
      devops_ref: <tag>
      exclude: |
        scripts/vendored_module.py
```

A second caller runs the scheduled mode on a `schedule` trigger with the same inputs and
`mode: scheduled`.

## This DevOps repository only

The following workflows are **not** meant as the primary `uses:` target for application quality
pipelines. They maintain **this** repo’s workflows, scripts, and supply-chain signals.

### `devops-ci.yml`

**Purpose:** Single entry workflow for most pushes/PRs on this repo: **path-filtered jobs** (via
`dorny/paths-filter`) for **workflow lint** ([commondevops `common-infra-lint.yml`](https://github.com/pirlruc/commondevops)
at the same SHA as [`common-supply-chain.yml`](../.github/workflows/common-supply-chain.yml);
actionlint + zizmor + shellcheck + hadolint), **supply chain** ([commondevops
`common-scorecard.yml`](https://github.com/pirlruc/commondevops) at that SHA), and **one scripts job**
(**pytest**, **pylint**, **interrogate**, Radon CC, Radon MI after a single **`uv sync`**; **gate**
lists failing tools). `ci-scripts` and `python-quality.yml` stay in-repo.

**Triggers:** `push` and `pull_request` on `main`, plus **`workflow_dispatch`**. Path filters
skip scripts vs workflow jobs. Dependabot PRs get checks (PDO-WF-001).

**`GITHUB_TOKEN` scopes:** Vary by job (`contents`, `pull-requests` on **`changes`** for path
filtering, `security-events`, `id-token` on **`ci-supply-chain`**). Nested reusable jobs appear in
the UI as `ci-workflow-lint / lint` and `ci-supply-chain / scorecard`.

Optional secret **`COMMONDEVOPS_READ_TOKEN`** (`contents:read` on private `pirlruc/commondevops`) is
passed as `checkout_token`. When unset the reusable falls back to `github.token` and must not fail
closed solely because the secret is missing.

______________________________________________________________________

### `devops-scheduled.yml`

**Purpose:** Weekly **Thursday 06:17 UTC** (`17 6 * * 4`) plus **`workflow_dispatch`**: the
commondevops security orchestrator (workflow lint, OpenSSF Scorecard, token audit, and rescans of
the images in the newest release, with their signatures verified), mutation testing through
`python-mutation.yml`, and the end-of-life watch. The mutation call passes the vendored
`scripts/python.profile.thresholds.yml` and a stricter `min_score` of 85. A second call runs
`fixtures/database` with its Compose file. The end-of-life watch is commondevops
`common-eol-watch`: one issue for a Python version or an image base (Debian, Alpine, Node) that is
within 90 days of its end of life. `scheduled-scripts` runs
`python-scripts.yml` in `mode: scheduled` on `fixtures/flat`. The `registry` job calls
containerdevops `container-registry-sweep` for `ci-python` in list mode: it names the old `ci-run-*`
handoff versions that no tagged index references and deletes nothing.

**`GITHUB_TOKEN` scopes:** Per job (`contents`, `actions`, `issues`, `packages`, `security-events`,
`id-token`). The sweep needs `packages: write` also in list mode, because GitHub checks the
permissions of a reusable when the caller starts.

Callers map **`SCORECARD_TOKEN`** to the reusable secret id **`repo_token`**.
`blocking` and `publish_results` follow `repository.private == false`, so
Scorecard blocks and publishes in this public repository. A private caller
stays advisory unless it maps a classic PAT with `repo` scope:
`GITHUB_TOKEN` cannot `ListCommits` on a private repository.

______________________________________________________________________

### `publish-pypi.yml`

**Purpose:** Build with `uv build` and publish **this** repository’s package to PyPI using **Trusted
Publishing (OIDC)**.

**Triggers:** **`workflow_dispatch` only** (manual). Pin or extend the workflow if you need
tag-scoped builds.

**Environment:** **`pypi`** — use GitHub Environment protection rules for approval gates.

**`GITHUB_TOKEN` scopes:** `contents: read`, `id-token: write`.

**Secrets:** None on GitHub; configure the
[PyPI trusted publisher](https://docs.pypi.org/trusted-publishers/) for this repository.

______________________________________________________________________

## `python-release.yml`

The build job (`contents: read`) builds a sdist and a wheel with `uv build`, runs
`twine check --strict`, compares both versions with the tag without its leading
`v`, syncs the project with `uv sync --locked`, and writes `sbom.cdx.json`. On a
tag, commondevops `common-release-sign` then signs each file with cosign,
attests it, verifies signature and attestation, and attaches every file with its
`.sha256` sidecar to the GitHub Release (SC-SIGN-001, SC-SIGN-004). The release
notes gain a `pip install` line for the wheel with `#sha256=`, and a last job
installs that wheel in a digest-pinned `python:3.13-slim` image. A public
repository installs from the release URL. A private repository installs the
downloaded asset after the sidecar matches.

The certificate of a signature names the commondevops workflow; the repository
extension names the caller:

```bash
cosign verify-blob --bundle <file>.sigstore.json \
  --certificate-identity-regexp '^https://github\.com/pirlruc/commondevops/\.github/workflows/common-release-sign\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-github-workflow-repository <owner>/<repo> <file>
```

Inputs: `devops_repository` and `devops_ref` (CI-034, as for
`python-package.yml`), `working_directory`, `python_version`, `build_constraints`
(required, a hash-locked build backend file relative to `working_directory`; the
build runs with `--require-hashes`, CI-039), `sign` (default `true`), `attest`
(default `true`; a private repository without attestations passes `false`) and
`runs_on`. The optional secret `checkout_token` reads a private DevOps checkout.
The caller commits a `uv.lock`. A release that exists gets the files added; a
published asset is never replaced. Artifacts are kept 1 day (CI-041). PyPI
Trusted Publishing stays in the caller. The caller grants `contents: write`,
`id-token: write`, and `attestations: write` on the release job.

## Runner of a job

Every reusable workflow takes `runs_on`, a JSON value for `runs-on` with the
default `"ubuntu-24.04"`. A self-hosted caller passes an array of labels, such as
`'["self-hosted","linux"]'`. Its runner needs `jq`, and Docker for the container
jobs, and passes `container_user` to `python-quality.yml`.

## Scan reports

The findings upload of commondevops (`common-scan-upload`) picks the parser by
file name. The `quality-bundle` artifact of `python-quality.yml` holds
`gitleaks.json`, `semgrep.json`, `bandit.json`, `pip_audit.json`, `grype.json`
and `sbom-cdx.json`; pass `pattern: quality-bundle*`. `python-scripts.yml`
uploads `python-scripts-reports-*` with `bandit.json` (mode `gates`) and one
`lock-N/pip-audit.json` per audited lock. The CycloneDX ending `-cdx.json` and
the pip-audit and bandit names need commondevops v6.36.0.

This repository uploads its own reports with an `upload-scans` job, only while the
repository variable `DEFECTDOJO_URL` is set. `devops-ci.yml` runs it on a push to
`main` or a manual run: the `common-*-results` of the ops jobs, the `pip_audit.json`
of `ci-scripts` (`scripts-audit-results`). The reports of the fixture calls
(`quality-bundle`, `python-scripts-reports-*`) stay out: the fixtures hold findings on
purpose. `devops-scheduled.yml` runs it after the security orchestrator, the
published image rescans (`published-*`) included. The secrets `CF_ACCESS_CLIENT_ID` and
`CF_ACCESS_CLIENT_SECRET` pass Cloudflare Access. A caller does the same with its
own job; nothing here uploads for it.

## Dependabot and pins

Schedule is **monthly** ([`.github/dependabot.yml`](../.github/dependabot.yml)). Manifests live
under [`.github/dependencies/github-actions-pins.json`](../.github/dependencies/github-actions-pins.json). Apply GitHub Actions bumps via
`github-actions-pins.json` + `python3 -m scripts.github_actions_pins --check`.

Gitleaks and Semgrep ship in the ci-lint image that the shield job pins by
digest. `qa-secrets-sast` installs nothing and fails when either is missing
(PY-SEC-002, PY-SEC-003).

## What the quality gates of `working_directory` cover

`python-quality.yml` measures the folder in `working_directory` and nothing
above it. The static tools leave out its top-level `scripts/`, every virtual
environment, `build/`, `dist/`, `node_modules/`, `docs/guardrails`, each nested
git checkout (an initialized submodule) and `generated_paths`. An average such as
the maintainability index therefore differs from a run at the repository root
that reads more files. A local check runs from `working_directory` with the same
exclusions. Scripts at the repository root are gated by `python-scripts.yml`.

Only the static job runs `ruff check` and `ruff format --check`.

With `uv_workspace: true`, `deptry` runs in each workspace member against that
member's dependencies and `[tool.deptry]`, and in the root when the root is a
package. The run fails when a member gives no report. `python-mutation.yml` has
the same input and then syncs every member (`--all-packages`).

## Job container user

The four container jobs of `python-quality.yml` run as `container_user`, a
numeric uid with an optional gid, default `1001:1001`: the account of the hosted
Ubuntu runner, which owns the workspace. A self-hosted runner passes its own
`id -u`:`id -g`. Root is refused. The one exception is the test job of a caller
that sets `test_compose_file`: it runs as root, because the Docker socket belongs
to a host group that the container does not know. The images have no passwd entry
for the runner uid, so code that calls `pwd.getpwuid` on the current user fails
there; `HOME` is set.

Semgrep (PY-SEC-002) and Locust stay in isolated `requirements.txt` files because Semgrep’s
`tomli~=2.0.1` conflicts with pip-audit’s `tomli>=2.2.1`.

## Local CI parity

```bash
uv sync && uv run pytest && uv run mypy src scripts
sh scripts/check-ci-local.sh
```

The script runs the scripts package gates and the hash-lock installs on the host, then
`scripts/run-ops-local.sh` runs the commondevops jobs of `devops-ci.yml` with the pinned
version, in its images. The smoke call of `python-quality` needs the private ci-python
image: `sh scripts/check-consumer-quality.sh fixtures/quality` runs its script there.
