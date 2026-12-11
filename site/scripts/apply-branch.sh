#!/usr/bin/env bash
# Apply only the fork's changes since upstream main, including merged changes.
# Run in a clean release checkout with full history and the three refs fetched.
# Usage: apply-branch.sh <release tag> <branch tip> <upstream main>
set -euo pipefail
tag=${1:?release tag}
tip=${2:?branch tip}
upstream_main=${3:?upstream main}
if ! git diff --quiet || ! git diff --cached --quiet; then
  echo "SolidCat apply requires a clean index and working tree" >&2
  exit 1
fi
if [ "$(git rev-parse HEAD)" != "$(git rev-parse "$tag^{commit}")" ]; then
  echo "SolidCat apply requires a checkout of $tag" >&2
  exit 1
fi
base=$(git merge-base "$upstream_main" "$tip")
if ! git diff --binary --full-index "$base" "$tip" | git apply --3way --allow-empty; then
  echo "SolidCat does not apply to $tag (branch $tip); rebase the branch onto $tag" >&2
  # A failed three-way apply may leave conflicts. Restore the clean release so
  # callers can retry the existing live-release fallback.
  git reset --hard HEAD
  exit 1
fi
