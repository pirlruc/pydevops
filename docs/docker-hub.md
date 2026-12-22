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

Release 3.14.0 is published to Docker Hub and GitHub Packages.
`python-quality.yml` runs static, supply-chain, and test jobs in the
GHCR image. dast stays on the host.

### Tags

| Tag | Meaning |
|-----|---------|
| `3.14.0` / `3.14.0-debian` / `latest` / `latest-debian` | Debian index `sha256:09f46427cce53e7cc71369a8635633d728aa8db812a936543cd40a07360c8c0d` |
| `3.14.0` `linux/amd64` (Actions) | `sha256:d0c26f92e7d19ae6f86a7d9405da548b83d4432e74e727f6ab01b419aaf622a4` |
| `3.14.0-alpine` / `latest-alpine` | Alpine index `sha256:43dac4c01d279b71e5032c4f233845c6ba9ab756763b312c1175acb13c98f0bf` |
| `3.14.0-alpine` `linux/amd64` (Actions) | `sha256:a4f805a5392beb620f66bd5f41ec720bea8bf364cca09dacecbb97e966c71a08` |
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
  pirlruc/ci-python@sha256:d0c26f92e7d19ae6f86a7d9405da548b83d4432e74e727f6ab01b419aaf622a4 \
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
  ghcr.io/pirlruc/ci-python@sha256:d0c26f92e7d19ae6f86a7d9405da548b83d4432e74e727f6ab01b419aaf622a4
```

The registry also stores BuildKit provenance (`mode=max`) and an SBOM.

## License

MIT. Source: <https://github.com/pirlruc/pydevops>
