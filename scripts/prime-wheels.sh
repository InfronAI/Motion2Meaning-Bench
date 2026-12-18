#!/bin/bash
# Optional when PyPI is reachable from the host but Docker builds download slowly.
set -euo pipefail
case "$(docker version --format '{{.Server.Arch}}')" in
    arm64) platform=manylinux2014_aarch64 ;;
    amd64) platform=manylinux2014_x86_64 ;;
    *) echo 'Unsupported Docker architecture' >&2; exit 1 ;;
esac
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
python3 -m venv "$temp/host"
mkdir "$temp/wheels"
"$temp/host/bin/python" -m pip download --no-deps --only-binary=:all: \
    --platform "$platform" --python-version 3.12 --abi cp312 \
    --dest "$temp/wheels" imageio-ffmpeg==0.6.0 pillow==11.3.0
docker build --no-cache -f - "$temp/wheels" <<'DOCKER'
FROM python:3.12-slim-bookworm
COPY *.whl /tmp/pkgs/
RUN --mount=type=cache,target=/wheels,id=m2m-video,sharing=locked cp /tmp/pkgs/*.whl /wheels/
DOCKER
