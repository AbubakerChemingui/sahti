#!/usr/bin/env bash
# Renders every source in docs/diagrams/src/ (Mermaid *.mmd, PlantUML *.puml) to docs/diagrams/<name>.png,
# so the committed images always match their source text (course checklist: images + source).
# Needs Node.js. Uses the Mermaid CLI through npx; set PUPPETEER_EXECUTABLE_PATH to use an
# installed Chrome instead of downloading one. The PlantUML ones also need Java and Graphviz.
set -euo pipefail
cd "$(dirname "$0")/../docs/diagrams/src"
cfg=$(mktemp)
if [[ -n "${PUPPETEER_EXECUTABLE_PATH:-}" ]]; then
  printf '{"executablePath":"%s","args":["--no-sandbox"]}' "$PUPPETEER_EXECUTABLE_PATH" > "$cfg"
else
  printf '{"args":["--no-sandbox"]}' > "$cfg"
fi
for src in *.mmd; do
  name="${src%.mmd}"
  size=(-w 1600 -s 2)   # wide enough to read every label when the picture is enlarged
  # Class diagrams are wide: render them on a wider canvas so the members stay readable.
  if grep -q '^classDiagram' "$src"; then size=(-w 4000 -s 1.5); fi
  # The diagrams drawn from the code hold every module or table: wider too.
  if [[ "$name" == *_built ]] && ! grep -q '^classDiagram' "$src"; then size=(-w 2400 -s 1.5); fi
  npx -y @mermaid-js/mermaid-cli@11 -p "$cfg" -i "$src" -o "../${name}.png" "${size[@]}" -b white -q
  echo "rendered ${name}.png"
done
for src in *.puml; do
  npx -y plantuml-cli@1 -Sdpi=300 -tpng -o .. "$src"
  echo "rendered ${src%.puml}.png"
done
rm -f "$cfg"
