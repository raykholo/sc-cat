#!/usr/bin/env python3
"""Add SolidCat's feature selection to the applied upstream packaging script."""
import sys
import tomllib
from pathlib import Path

with Path('apps/solidcraft/Cargo.toml').open('rb') as manifest:
    defaults = tomllib.load(manifest)['features']['default']
features = ['solidcat'] + [feature for feature in defaults if feature != 'usage-stats']
# Qualify the features: packaging selects the CLI and sometimes Quick Look too.
features = ','.join('solidcraft/' + feature for feature in features)
if any(char not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-/,' for char in features):
    sys.exit('Unexpected character in desktop feature names')
script = Path(sys.argv[1])
source = script.read_text()
command = 'cargo build --release --locked -p solidcraft '
if command not in source or source.count('cargo build --') != source.count(command):
    sys.exit('Packaging cargo build calls changed; review feature selection before releasing')
replacement = f'cargo build --release --locked --no-default-features --features "{features}" -p solidcraft '
script.write_text(source.replace(command, replacement))
print(f'Desktop features: {features}')
