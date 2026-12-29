#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
"${JAVA_HOME:+$JAVA_HOME/bin/}javac" -encoding UTF-8 -d "$OUT" test/VerifySigning.java
"${JAVA_HOME:+$JAVA_HOME/bin/}java" -cp "$OUT" id.rusaai.ondevice.VerifySigning
