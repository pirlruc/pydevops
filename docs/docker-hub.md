# ci-python

Short-lived Python quality image for GitHub Actions. Not a product runtime —
no `HEALTHCHECK`.

## Image

| Item | Value |
|------|--------|
| Docker Hub | `pirlruc/ci-python` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |
| Base | Debian 13 via `dhi.io/python` for the unsuffixed tag; Alpine 3.24 for `-alpine` |

Release 3.18.0 is published to Docker Hub and GitHub Packages.
`python-quality.yml` runs static, supply-chain, and test jobs in the
GHCR image. dast stays on the host.

### Tags

| Tag | Meaning |
|-----|---------|
| `3.18.0` / `3.18.0-debian` / `latest` / `latest-debian` | Debian index `sha256:e96b8d92f2b9013deaf1b4a27b742d0a0adcf277fc65e78e2f6be19692c888ef` |
| `3.18.0` `linux/amd64` (Actions) | `sha256:b98a5246d10f058a3563de7c4bcc415dedc41d6f1f821ca1598cfa4f3596bcf9` |
| `3.18.0-alpine` / `latest-alpine` | Alpine index `sha256:f1dbc381d2d3952dcbf86f843b5c31c3d6256ad204192fb1be92b25f2a97ef87` |
| `3.18.0-alpine` `linux/amd64` (Actions) | `sha256:8015260aa98b9b5a293ddd1cd74d0ab32f08a55015131725040584106a3352b5` |
| `3.13.0` / `3.13.0-debian` (previous) | Debian index `sha256:0aff73d3926462576146e7fb4cdf9dc798200e223659e54b32f13a368c39e49a` |
| `3.13.0` `linux/amd64` | `sha256:6450e57fda692bc870c959899922b944dee5efa9213ec92d491f22c3f59f051b` |
| `3.13.0-alpine` (previous) | Alpine index `sha256:5a8f0f3ee6233143a7327d188ca0896d84df3bd3320f21c0cdcb73f5412eb841` |
| `3.13.0-alpine` `linux/amd64` | `sha256:dc4f97f87d1119df2e07f2742d873c023291c9272ec3e723bf5c6f354e4f6d30` |
| `3.3.0` / `3.3.0-debian` (previous) | Debian index `sha256:0aef20d62a9a5bee8ba7d5650bbd3a82e4d2f7535acb386207dc9670e597269a` |
| `3.3.0` `linux/amd64` (Actions) | `sha256:894d5ae1d9bd55d68262f4ed65cd6f57d7186038d7e8e8668dba443ee0ebfbbd` |
| `3.3.0-alpine` | Alpine index `sha256:5496e75f1c811cccee3542bfcd21ee62467cea91ce5c9945de76ecc59dcca524` |
| `3.3.0-alpine` `linux/amd64` (Actions) | `sha256:cb118f77b1251dffdd0a4d1ae95dfb7ba1c4653b86aeff6e577ae622bdab3f05` |
| `3.2.0` / `3.2.0-debian` | Previous Debian linux/amd64 `sha256:03cc8582f6751498ed2de1893f05123f1338bc802530dbea0b5b1bf52c3d004c` |
| `3.2.0-alpine` | Previous Alpine linux/amd64 `sha256:a0d5e489f3f866d9597652187a357dbad575bc2f244597d357260af58e016a83` |
| `3.1.2` | Previous Debian `sha256:0406ae7d5d15466c4d1c6a48ae28b749ee101674d3e2d2c69f3888675c427a1b` |
| `3.1.0-alpine` | Previous GHCR Alpine analysis. Digest `sha256:05571768e616c05a32d66919cf748da6108b79a879136f68acf29198a81fd32b` |

Debian owns the unsuffixed tag. Prefer a digest. `latest` is never the only tag.

## Hardened local run

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD:/workspace:ro" -w /workspace \
  pirlruc/ci-python@sha256:b98a5246d10f058a3563de7c4bcc415dedc41d6f1f821ca1598cfa4f3596bcf9 \
  ruff --version
```

## What is inside

ruff, pylint, mypy, pytest, bandit, pip-audit, syft, grype, jscpd, cloc, jq,
Node, and uv. Consumer project dependencies are not baked in. Jobs still run
`uv sync`.

## Verify a publish

The release images are signed keyless by the containerdevops publish
workflow. Verify the digest you pin:

```bash
cosign verify \
  --certificate-identity-regexp '^https://github.com/pirlruc/containerdevops/\.github/workflows/container-publish\.yml@' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  ghcr.io/pirlruc/ci-python@sha256:e96b8d92f2b9013deaf1b4a27b742d0a0adcf277fc65e78e2f6be19692c888ef
```

The registry also stores BuildKit provenance (`mode=max`) and an SBOM.

## License

MIT. Source: <https://github.com/pirlruc/pydevops>
