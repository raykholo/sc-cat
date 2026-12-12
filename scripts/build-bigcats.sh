#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 art/make_cat.py .lane/bigcats --bigcats
# Keep the mask generation timestamp current; only the original bank has a coat mask.
touch src/cat-mask.png
for breed in lion tiger; do
 python3 scripts/coat-preview.py coats/$breed.json tests/golden/$breed.png
done
bash build.sh
