#!/usr/bin/env bash
# Install sitrep git hooks into the current repository.
#
# Usage: bash hooks/install.sh [--server-url URL] [--project-id ID]
#
# This creates a .githooks directory, copies the hooks there, and configures
# git to use it. It also creates a .sitrep.yaml if one doesn't exist.

set -euo pipefail

SERVER_URL=""
PROJECT_ID="default"

while [[ $# -gt 0 ]]; do
    case $1 in
        --server-url) SERVER_URL="$2"; shift 2 ;;
        --project-id) PROJECT_ID="$2"; shift 2 ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(git rev-parse --show-toplevel)"

mkdir -p "$REPO_ROOT/.githooks"

cp "$SCRIPT_DIR/post-commit" "$REPO_ROOT/.githooks/post-commit"
chmod +x "$REPO_ROOT/.githooks/post-commit"

cp "$SCRIPT_DIR/post-push" "$REPO_ROOT/.githooks/post-push"
chmod +x "$REPO_ROOT/.githooks/post-push"

git config core.hooksPath .githooks

if [ ! -f "$REPO_ROOT/.sitrep.yaml" ] && [ -n "$SERVER_URL" ]; then
    cat > "$REPO_ROOT/.sitrep.yaml" <<EOF
server_url: "$SERVER_URL"
project_id: "$PROJECT_ID"
EOF
    echo "Created .sitrep.yaml"
fi

echo "Sitrep hooks installed successfully."
echo "  Hooks directory: .githooks/"
echo "  git core.hooksPath: .githooks"
[ -n "$SERVER_URL" ] && echo "  Server URL: $SERVER_URL"
echo "  Project ID: $PROJECT_ID"
