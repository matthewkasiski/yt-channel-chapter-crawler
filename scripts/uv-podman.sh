# shellcheck shell=bash
# Source this file to run uv inside a Podman container:
#   source uv-podman.sh
#
# Override the image if needed:
#   UV_PODMAN_IMAGE=ghcr.io/astral-sh/uv:python3.14-alpine source uv-podman.sh

UV_PODMAN_IMAGE="${UV_PODMAN_IMAGE:-ghcr.io/astral-sh/uv:python3.14-trixie-slim}"
export UV_PODMAN_IMAGE

# Put an executable `uv` wrapper on PATH so child shells (e.g. make) find it.
UV_PODMAN_BIN_DIR="${XDG_CACHE_HOME:-${HOME}/.cache}/uv-podman/bin"
mkdir -p "$UV_PODMAN_BIN_DIR"
cat > "${UV_PODMAN_BIN_DIR}/uv" <<'EOF'
#!/bin/sh
exec podman run --rm \
  --userns=keep-id \
  --workdir /workspace \
  --volume "$PWD:/workspace:Z" \
  --volume "${HOME}/.cache/uv:/tmp/uv-cache" \
  --env UV_CACHE_DIR=/tmp/uv-cache \
  --env HOME=/tmp/uv-home \
  "${UV_PODMAN_IMAGE:-ghcr.io/astral-sh/uv:python3.14-trixie-slim}" \
  uv "$@"
EOF
chmod +x "${UV_PODMAN_BIN_DIR}/uv"
export PATH="${UV_PODMAN_BIN_DIR}:${PATH}"

uv-podman() {
  "${UV_PODMAN_BIN_DIR}/uv" "$@"
}
