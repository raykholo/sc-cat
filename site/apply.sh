#!/usr/bin/env bash
# Run inside a checkout of tangency-labs/solidcraft at a release tag (full history).
# Applies SolidCAT to it: the cat branch of raykholo/solidcraft cherry-picked onto the tag, and the
# `solidcat` cargo feature made a default feature of the desktop app, so the packaging scripts build it.
# Usage: apply.sh <release tag> [branch, default cat]
set -euo pipefail
tag=${1:?release tag}
branch=${2:-cat}
git fetch -q https://github.com/raykholo/solidcraft.git "$branch"
tip=$(git rev-parse FETCH_HEAD)
base=$(git merge-base "$tag" "$tip")
git -c user.name=solidcat -c user.email=solidcat@users.noreply.github.com cherry-pick "$base..$tip"
sed -i.bak 's/^default = \[/default = ["solidcat", /' apps/solidcraft/Cargo.toml
rm -f apps/solidcraft/Cargo.toml.bak
grep -n '^default = \["solidcat"' apps/solidcraft/Cargo.toml
