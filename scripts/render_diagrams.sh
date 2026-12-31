#!/usr/bin/env bash
# Renders every PlantUML source of docs/diagrams/src/ to docs/diagrams/<name>.png,
# so the committed images always match their source text (course checklist: images + source).
# Needs Node.js (npx downloads PlantUML), Java and Graphviz.
set -euo pipefail
cd "$(dirname "$0")/../docs/diagrams/src"
export PLANTUML_LIMIT_SIZE=16384   # the default, 4096 pixels, would cut the widest pictures
for src in *.puml; do
  npx -y plantuml-cli@1 -Sdpi=220 -tpng -o .. "$src"
  echo "rendered ${src%.puml}.png"
done
