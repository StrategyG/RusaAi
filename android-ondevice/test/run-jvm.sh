#!/usr/bin/env bash
# Compiles actual pure Logic source from MainActivity without fake Android stubs.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$(mktemp -d)"
trap 'rm -rf "$OUT"' EXIT
python3 - "$OUT/Logic.java" <<'PY'
import pathlib,sys
s=pathlib.Path('app/src/main/java/id/rusaai/ondevice/MainActivity.java').read_text()
imports='\n'.join(x for x in s.splitlines() if x.startswith(('import java.','import javax.')))
pathlib.Path(sys.argv[1]).write_text('package id.rusaai.ondevice;\n'+imports+'\n'+s[s.index('class Logic {'):])
PY
JAVAC="${JAVA_HOME:+$JAVA_HOME/bin/}javac"
JAVA="${JAVA_HOME:+$JAVA_HOME/bin/}java"
compiler=("$JAVAC")
if ! command -v "$JAVAC" >/dev/null; then
  compiler=("$JAVA" -m jdk.compiler/com.sun.tools.javac.Main)
fi
"${compiler[@]}" -encoding UTF-8 -d "$OUT" "$OUT/Logic.java" \
  app/src/main/java/id/rusaai/ondevice/StatistikPemakaian.java \
  app/src/main/java/id/rusaai/ondevice/TindakLanjut346.java \
  app/src/main/java/id/rusaai/ondevice/FlowTransport347.java \
  app/src/main/java/id/rusaai/ondevice/PromptLokal350.java test/PromptLokal350Test.java \
  app/src/main/java/id/rusaai/ondevice/KeamananLokal350.java test/KeamananLokal350Test.java \
  app/src/main/java/id/rusaai/ondevice/Deterministik353.java app/src/main/java/id/rusaai/ondevice/Izin353.java test/Deterministik353Test.java \
  app/src/main/java/id/rusaai/ondevice/Penalaran354.java test/Penalaran354Test.java \
  app/src/main/java/id/rusaai/ondevice/Pola355.java test/Pola355Test.java \
  app/src/main/java/id/rusaai/ondevice/Adaptif356.java test/Adaptif356Test.java \
  app/src/main/java/id/rusaai/ondevice/Marketplace359.java app/src/main/java/id/rusaai/ondevice/OutboundGuard359.java test/Marketplace359Test.java \
  app/src/main/java/id/rusaai/ondevice/Router8.java app/src/main/java/id/rusaai/ondevice/Bobot8.java app/src/main/java/id/rusaai/ondevice/BantuTepat.java app/src/main/java/id/rusaai/ondevice/Privasi360.java test/BantuTepatTest.java test/Tepat9RegressionTest.java test/Privasi360Test.java \
  app/src/main/java/id/rusaai/ondevice/RumusBisnis.java app/src/main/java/id/rusaai/ondevice/UsulRumus.java test/RumusBisnisTest.java test/BatasBisnisTest.java \
  app/src/main/java/id/rusaai/ondevice/Bisnis361.java app/src/main/java/id/rusaai/ondevice/Kanal361.java app/src/main/java/id/rusaai/ondevice/Profil361.java app/src/main/java/id/rusaai/ondevice/AkunToko.java test/Bisnis361Test.java test/AkunTokoTest.java \
  app/src/main/java/id/rusaai/ondevice/ModelUnduh.java test/ModelUnduhTest.java \
  test/LogicTest.java test/StatistikPemakaianTest.java test/TindakLanjut346Test.java test/FlowTransport347Test.java test/ReleaseAssetsTest.java test/FullRagReleaseAssetsTest.java
if [[ "${1:-}" == "--a2a-it" ]]; then
  [[ $# = 3 && -f "$2/agent-card.json" && -f "$2/send-message.json" ]] || exit 2
  "${compiler[@]}" -encoding UTF-8 -cp "$OUT" -d "$OUT" test/A2aIT.java
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.A2aIT "$2" "$3"
elif [[ "${1:-}" == "--verify-assets" ]]; then
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.ReleaseAssetsTest app/src/main/assets
elif [[ "${1:-}" == "--verify-full-rag-assets" ]]; then
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.FullRagReleaseAssetsTest app/src/main/assets
else
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.ReleaseAssetsTest --self-test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.ModelUnduhTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.LogicTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.StatistikPemakaianTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.TindakLanjut346Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.FlowTransport347Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.PromptLokal350Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.KeamananLokal350Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Deterministik353Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Penalaran354Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Pola355Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Adaptif356Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Marketplace359Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Privasi360Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.BantuTepatTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Tepat9RegressionTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.Bisnis361Test
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.AkunTokoTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.RumusBisnisTest
  "$JAVA" -cp "$OUT" id.rusaai.ondevice.BatasBisnisTest
fi
