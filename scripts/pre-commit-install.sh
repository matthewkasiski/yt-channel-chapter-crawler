#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
HOOKS_DIR="$(git rev-parse --git-path hooks)"

mkdir -p "$HOOKS_DIR"

cat > "${HOOKS_DIR}/pre-commit" <<'EOF'
#!/bin/sh
set -eu

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

if ! command -v uv >/dev/null 2>&1 && [ -f ./scripts/uv-podman.sh ]; then
  . ./scripts/uv-podman.sh
fi

exec make test
EOF

cp "${REPO_ROOT}/scripts/post-checkout" "${HOOKS_DIR}/post-checkout"
chmod +x "${HOOKS_DIR}/pre-commit" "${HOOKS_DIR}/post-checkout"
echo "Installed pre-commit and post-checkout hooks at ${HOOKS_DIR}"
