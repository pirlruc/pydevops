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

Release 5.0.0 is published to Docker Hub and GitHub Packages.
`python-quality.yml` runs static, supply-chain, and test jobs in the
GHCR image. dast stays on the host.

### Tags

| Tag | Meaning |
|-----|---------|
| `5.0.0` / `5.0.0-debian` / `latest` / `latest-debian` | Debian index `sha256:4037d6f59a90e4ead2837a493c8be4def7b8e81c6df486866bd76a5e009d7abc` |
| `5.0.0` `linux/amd64` (Actions) | `sha256:72bb9fa407da6a829c8dcd8e69b256f46d4d49f0a7f07fc03a1bfca01050aa2d` |
| `5.0.0-alpine` / `latest-alpine` | Alpine index `sha256:a6e1cc2303033fa1249dbc4d487c65eba652658100cd54cf312c980d45dfee9e` |
| `5.0.0-alpine` `linux/amd64` (Actions) | `sha256:a0d5454ff074b5492ca136c26bca9089b37d1e50d68767ba057967151ec9d1cf` |
| `4.0.2` / `4.0.2-debian` (previous) | Debian index `sha256:7ad218c7e94d80417b8e98faa10802e36618525dc512887660da47d25c594696` |
| `4.0.2` `linux/amd64` (Actions) | `sha256:92eca37f544788ac14c72841ed66e05403fd04de09ef082e2eeb7e2a9777d87a` |
| `4.0.2-alpine` (previous) | Alpine index `sha256:2e3f068b2404a0c321b143631fc7da897a7a3f1f9500c5e6df5c8dfb2d6571ae` |
| `4.0.2-alpine` `linux/amd64` (Actions) | `sha256:79bfd22d31f011b29c85402514477d7a4221c6514ce3671600b139b58b5534f5` |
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
  pirlruc/ci-python@sha256:72bb9fa407da6a829c8dcd8e69b256f46d4d49f0a7f07fc03a1bfca01050aa2d \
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
  ghcr.io/pirlruc/ci-python@sha256:4037d6f59a90e4ead2837a493c8be4def7b8e81c6df486866bd76a5e009d7abc
```

The registry also stores BuildKit provenance (`mode=max`) and an SBOM.

## License

Apache License 2.0, with its LICENSE and NOTICE in the source. Source: <https://github.com/pirlruc/pydevops>
