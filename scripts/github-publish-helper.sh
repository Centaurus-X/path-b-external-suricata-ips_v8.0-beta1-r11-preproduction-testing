#!/usr/bin/env bash
# Path-B v8.0 — GitHub publishing helper.
set -euo pipefail

TAG="v8.0-beta1-r3"
TITLE="Path-B v8.0-beta1-r3 FlowBus Live Lab"
NOTES="RELEASE_NOTES-v8.0-beta1-r3.md"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --tag) TAG="$2"; shift 2 ;;
        --title) TITLE="$2"; shift 2 ;;
        --notes) NOTES="$2"; shift 2 ;;
        -h|--help)
            cat <<'HELP'
Usage:
  bash scripts/github-publish-helper.sh [--tag v8.0-beta1-r3] [--title "..."] [--notes RELEASE_NOTES-v8.0-beta1-r3.md]
HELP
            exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done

git status --short
if [[ ! -r "$NOTES" ]]; then
    echo "Notes file not readable: $NOTES" >&2
    exit 1
fi

git tag -a "$TAG" -m "$TITLE" 2>/dev/null || true
printf 'Created or kept tag: %s\n' "$TAG"

if command -v gh >/dev/null 2>&1; then
    gh release create "$TAG" --title "$TITLE" --notes-file "$NOTES" || true
else
    echo "gh CLI not installed; tag only."
fi
