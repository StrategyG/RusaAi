#!/bin/bash
# Uji integrasi agent A2A: agent palsu lokal, respons nyata via curl,
# verifikasi Logic APK (A2aIT). Pengganti run-bridge-it.sh (3.23:
# jembatan MCP<->A2A dihapus total dari APK).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/workspace/tools/jdk-17.0.21.1+2/bin:$PATH"
OUT=/tmp/a2a-it; rm -rf "$OUT"; mkdir -p "$OUT"
python3 test/a2a_fake_server.py > "$OUT/fake.log" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true' EXIT
sleep 1
curl -s http://127.0.0.1:18766/.well-known/agent-card.json > "$OUT/agent-card.json"
curl -s -X POST http://127.0.0.1:18766/a2a -H 'Content-Type: application/json' -H 'A2A-Version: 1.0' \
  -d '{"jsonrpc":"2.0","id":1,"method":"SendMessage","params":{"message":{"messageId":"m1","role":"ROLE_USER","parts":[{"text":"cari rak dapur"}]}}}' > "$OUT/send-message.json"
CP="$PWD/sdk/platforms/android-35/android.jar:manual/work/genai/classes.jar:manual/work/core/classes.jar:manual/deps/guava.jar:manual/deps/protobuf-javalite.jar:manual/deps/annotation.jar"
mkdir -p "$OUT/classes"
javac -encoding UTF-8 -source 17 -target 17 -cp "$CP" -d "$OUT/classes" \
  app/src/main/java/id/rusaai/ondevice/MainActivity.java
javac -encoding UTF-8 -cp "$OUT/classes" -d "$OUT/classes" test/A2aIT.java
java -cp "$OUT/classes" id.rusaai.ondevice.A2aIT "$OUT"
