# syntax=docker/dockerfile:1
# Python quality image. Debian owns unsuffixed tags (glibc, consumer uv sync).
# No HEALTHCHECK. kics-scan disable=b03a748a-542d-44f4-bb86-9199ab4fd2d5
# Base tag in a comment for DOCKER-BUILD-003: dhi.io/python:3.13-debian13-dev

FROM dhi.io/node:24-debian13-dev@sha256:b9990c7e1497a64a023bd19e879fe7b7756b6677e96519187d391c528223d6e6 AS jscpd
WORKDIR /opt/jscpd
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts

FROM dhi.io/python:3.13-debian13-dev@sha256:18f6171c15cd8c20ee977114a210b65d699485d62f5b63961a96b8f8f44bd647 AS quality
COPY --from=dhi.io/uv:0-debian13@sha256:e1409c5a487d0b44b55776aa1f69984ab7751f6b414d589a6f2ff59bb943c82f \
  /uv /usr/local/bin/uv
COPY requirements.txt /tmp/requirements.txt
RUN /usr/local/bin/uv venv /opt/quality --python /usr/bin/python3 \
 && /usr/local/bin/uv pip install --python /opt/quality/bin/python --no-cache --require-hashes \
      -r /tmp/requirements.txt \
 && rm -f /tmp/requirements.txt

FROM dhi.io/python:3.13-debian13-dev@sha256:18f6171c15cd8c20ee977114a210b65d699485d62f5b63961a96b8f8f44bd647

LABEL org.opencontainers.image.title="ci-python" \
      org.opencontainers.image.description="Python quality toolchain: uv, quality CLIs, jscpd, syft, grype, cloc, jq, gzip. Debian 13. Non-root 1000:1000, linux/amd64." \
      org.opencontainers.image.source="https://github.com/pirlruc/pydevops" \
      org.opencontainers.image.vendor="pirlruc" \
      org.opencontainers.image.licenses="Apache-2.0"

ENV PATH="/opt/quality/bin:/opt/jscpd/node_modules/.bin:/usr/local/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      cloc=2.04-1 \
      jq=1.8.2-2+deb13u0+dhi0 \
      gzip=1.13-1+deb13u1+dhi2 \
      git=1:2.47.3-0+deb13u1+dhi4 \
      ca-certificates=20250419+deb13u1+dhi0 \
 && rm -rf /var/lib/apt/lists/* \
 && if ! awk -F: '$3 == 1000 { found = 1 } END { exit !found }' /etc/passwd; then \
      printf 'ci:x:1000:1000::/home/ci:/bin/sh\n' >> /etc/passwd; \
    fi \
 && if ! awk -F: '$3 == 1000 { found = 1 } END { exit !found }' /etc/group; then \
      printf 'ci:x:1000:\n' >> /etc/group; \
    fi \
 && mkdir -p /home/ci /workspace \
 && chown -R 1000:1000 /workspace /home/ci \
 && rm -rf /usr/lib/python3/dist-packages/pip \
      /usr/lib/python3/dist-packages/pip-*.dist-info \
      /usr/share/python-wheels/pip-*.whl \
      /usr/bin/pip /usr/bin/pip3

COPY --from=dhi.io/syft:1-debian13@sha256:1442dea43a43ef87792cc78e39f2edf1ff0924df0765b0a71847a93f8f613af2 \
  /usr/bin/syft /usr/local/bin/syft
COPY --from=dhi.io/grype:0-debian13@sha256:ff054f8bcdeef62bdffd0d618d5758fda8eba72304ca6f6634c637d8a4b5e1d3 \
  /usr/bin/grype /usr/local/bin/grype
COPY --from=dhi.io/node:24-debian13-dev@sha256:b9990c7e1497a64a023bd19e879fe7b7756b6677e96519187d391c528223d6e6 \
  /usr/bin/node /usr/local/bin/node
COPY --from=dhi.io/uv:0-debian13@sha256:e1409c5a487d0b44b55776aa1f69984ab7751f6b414d589a6f2ff59bb943c82f \
  /uv /usr/local/bin/uv
COPY --from=jscpd --chown=1000:1000 /opt/jscpd /opt/jscpd
COPY --from=quality --chown=1000:1000 /opt/quality /opt/quality

WORKDIR /workspace
RUN find / -xdev -type f \( -perm -4000 -o -perm -2000 \) -exec chmod a-s {} +
USER 1000:1000
ENTRYPOINT []
CMD ["sh"]
