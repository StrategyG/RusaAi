#!/usr/bin/env bash
# Synthetic fixture exclusively for validation. Never persist or distribute this key.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
K="${JAVA_HOME:+$JAVA_HOME/bin/}keytool"
"$K" -genkeypair -keystore "$OUT/test.p12" -storetype PKCS12 -storepass test-only-343 -keypass test-only-343 -alias fixture -keyalg RSA -keysize 2048 -validity 1 -dname CN=fixture > /dev/null 2>&1
"$K" -exportcert -keystore "$OUT/test.p12" -storepass test-only-343 -alias fixture -file "$OUT/cert.der" >/dev/null 2>&1
export RUSAAI_KEYSTORE="$OUT/test.p12" RUSAAI_STORE_PASSWORD=test-only-343 RUSAAI_KEY_PASSWORD=test-only-343 RUSAAI_KEY_ALIAS=fixture
export RUSAAI_RELEASE_CERT_SHA256="$(sha256sum "$OUT/cert.der" | cut -d' ' -f1)"
bash test/verify-signing.sh
if RUSAAI_RELEASE_CERT_SHA256="$(printf '%064d' 0)" bash test/verify-signing.sh; then echo "FAIL: mismatched cert accepted"; exit 1; fi
if RUSAAI_KEY_ALIAS=wrong bash test/verify-signing.sh; then echo "FAIL: wrong alias accepted"; exit 1; fi
if RUSAAI_KEY_PASSWORD=wrong bash test/verify-signing.sh; then echo "FAIL: wrong password accepted"; exit 1; fi
if RUSAAI_RELEASE_CERT_SHA256= bash test/verify-signing.sh; then echo "FAIL: missing pin accepted"; exit 1; fi
# Even a matching fingerprint must not turn a debug keystore into a release key.
"$K" -genkeypair -keystore "$OUT/test.p12" -storepass test-only-343 -keypass test-only-343 -alias debugfixture -keyalg RSA -keysize 2048 -validity 1 -dname "CN=Android Debug,O=Android,C=US" > /dev/null 2>&1
"$K" -exportcert -keystore "$OUT/test.p12" -storepass test-only-343 -alias debugfixture -file "$OUT/debug.der" >/dev/null 2>&1
if RUSAAI_KEY_ALIAS=debugfixture RUSAAI_RELEASE_CERT_SHA256="$(sha256sum "$OUT/debug.der" | cut -d' ' -f1)" bash test/verify-signing.sh; then echo "FAIL: debug identity accepted"; exit 1; fi
echo "SIGNING GATE: 6/6 PASS"
