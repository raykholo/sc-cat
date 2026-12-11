#!/usr/bin/env bash
# Run inside a checkout of tangency-labs/solidcraft at a release tag (full history).
# Applies SolidCat to it: the cat branch of raykholo/solidcraft applied onto the tag, and the
# `solidcat` cargo feature made a default feature of the desktop app, so the packaging scripts build it.
# Usage: apply.sh <release tag> [branch, default cat]
set -euo pipefail
tag=${1:?release tag}
branch=${2:-cat}
git fetch -q https://github.com/raykholo/solidcraft.git "$branch"
tip=$(git rev-parse FETCH_HEAD)
git fetch -q https://github.com/tangency-labs/solidcraft.git main
upstream_main=$(git rev-parse FETCH_HEAD)
bash "$(dirname "${BASH_SOURCE[0]}")/scripts/apply-branch.sh" "$tag" "$tip" "$upstream_main"
sed -i.bak 's/^default = \[/default = ["solidcat", /' apps/solidcraft/Cargo.toml
rm -f apps/solidcraft/Cargo.toml.bak
grep -n '^default = \["solidcat"' apps/solidcraft/Cargo.toml
