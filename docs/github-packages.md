# ci-python (GitHub Packages)

Same contents as the Docker Hub page. Not a product runtime — no `HEALTHCHECK`.

## Image

| Item | Value |
|------|--------|
| GHCR | `ghcr.io/pirlruc/ci-python` |
| Architectures | `linux/amd64` |
| User | non-root `1000:1000` |
| Base | Debian 13 (`ci-python`); Alpine 3.24 (`-alpine`) |

Published at 4.0.2 on GHCR and Docker Hub. Debian owns the unsuffixed tag.
`latest` and `latest-alpine` follow the newest release. The tag index is not the Actions
pin. `python-quality.yml` pins the Debian `linux/amd64` manifest for static,
supply-chain, and test.
dast stays on the host.

### Tags

| Tag | Digest |
|-----|--------|
| `4.0.2` / `4.0.2-debian` / `latest` / `latest-debian` | Debian index `sha256:7ad218c7e94d80417b8e98faa10802e36618525dc512887660da47d25c594696` |
| `4.0.2` `linux/amd64` (Actions) | `sha256:92eca37f544788ac14c72841ed66e05403fd04de09ef082e2eeb7e2a9777d87a` |
| `4.0.2-alpine` / `latest-alpine` | Alpine index `sha256:2e3f068b2404a0c321b143631fc7da897a7a3f1f9500c5e6df5c8dfb2d6571ae` |
| `4.0.2-alpine` `linux/amd64` (Actions) | `sha256:79bfd22d31f011b29c85402514477d7a4221c6514ce3671600b139b58b5534f5` |
| `3.13.0` / `3.13.0-debian` (previous) | Debian index `sha256:0aff73d3926462576146e7fb4cdf9dc798200e223659e54b32f13a368c39e49a` |
| `3.13.0` `linux/amd64` | `sha256:6450e57fda692bc870c959899922b944dee5efa9213ec92d491f22c3f59f051b` |
| `3.13.0-alpine` (previous) | Alpine index `sha256:5a8f0f3ee6233143a7327d188ca0896d84df3bd3320f21c0cdcb73f5412eb841` |
| `3.13.0-alpine` `linux/amd64` | `sha256:dc4f97f87d1119df2e07f2742d873c023291c9272ec3e723bf5c6f354e4f6d30` |
| `3.3.0` / `3.3.0-debian` (previous) | Debian index `sha256:0aef20d62a9a5bee8ba7d5650bbd3a82e4d2f7535acb386207dc9670e597269a` |
| `3.3.0` `linux/amd64` (previous) | `sha256:894d5ae1d9bd55d68262f4ed65cd6f57d7186038d7e8e8668dba443ee0ebfbbd` |
| `3.3.0-alpine` | Alpine index `sha256:5496e75f1c811cccee3542bfcd21ee62467cea91ce5c9945de76ecc59dcca524` |
| `3.3.0-alpine` `linux/amd64` (Actions) | `sha256:cb118f77b1251dffdd0a4d1ae95dfb7ba1c4653b86aeff6e577ae622bdab3f05` |

Prefer a digest. Pin the `linux/amd64` image manifest in Actions.

## Authentication

```bash
echo "$CR_PAT" | docker login ghcr.io -u USERNAME --password-stdin
docker pull ghcr.io/pirlruc/ci-python@sha256:92eca37f544788ac14c72841ed66e05403fd04de09ef082e2eeb7e2a9777d87a
```

## Hardened local run

```bash
docker run --rm \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --tmpfs /tmp:rw,noexec,nosuid,size=256m \
  -v "$PWD:/workspace:ro" -w /workspace \
  ghcr.io/pirlruc/ci-python@sha256:92eca37f544788ac14c72841ed66e05403fd04de09ef082e2eeb7e2a9777d87a \
  ruff --version
```

## Use as a GitHub Actions job container

```yaml
jobs:
  quality-static:
    runs-on: ubuntu-24.04
    permissions:
      packages: read
    container:
      image: ghcr.io/pirlruc/ci-python@sha256:92eca37f544788ac14c72841ed66e05403fd04de09ef082e2eeb7e2a9777d87a
      credentials:
        username: ${{ github.actor }}
        password: ${{ secrets.GITHUB_TOKEN }}
```

Digest-pin the container (CI-026). Do not float on `:latest`.

## Verify a publish

Pull the digest recorded in the release. Signing follows repository visibility
(`SC-SIGN-001` while private). Registry provenance is BuildKit `mode=max`.

## License

Apache License 2.0, with its LICENSE and NOTICE in the source. Source: <https://github.com/pirlruc/pydevops>
