#!/usr/bin/env bash
set -euo pipefail
SERIAL="${1:?emulator serial required}"
[[ "$SERIAL" = emulator-* ]]
test "$(adb -s "$SERIAL" shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || test "$(adb -s "$SERIAL" shell getprop ro.boot.qemu | tr -d '\r')" = 1
SDK="${ANDROID_HOME:?Android SDK required}"
TOOLS="$SDK/build-tools/35.0.0"
SRC="$(cd "$(dirname "$0")/colab-fixture" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/classes" "$WORK/dex"
javac -source 8 -target 8 -classpath "$SDK/platforms/android-35/android.jar" -d "$WORK/classes" "$SRC/Receiver.java"
"$TOOLS/d8" --min-api 26 --lib "$SDK/platforms/android-35/android.jar" --output "$WORK/dex" "$WORK/classes/id/rusaai/qc/colab/Receiver.class"
"$TOOLS/aapt2" link -I "$SDK/platforms/android-35/android.jar" --manifest "$SRC/AndroidManifest.xml" -o "$WORK/unsigned.apk"
(cd "$WORK/dex" && zip -q "$WORK/unsigned.apk" classes.dex)
keytool -genkeypair -keystore "$WORK/test.jks" -storepass android -keypass android -alias test -dname CN=Disposable-QC -keyalg RSA -keysize 2048 -validity 1 -noprompt >/dev/null 2>&1
"$TOOLS/zipalign" -f 4 "$WORK/unsigned.apk" "$WORK/aligned.apk"
"$TOOLS/apksigner" sign --ks "$WORK/test.jks" --ks-pass pass:android --key-pass pass:android --out "$WORK/fixture.apk" "$WORK/aligned.apk"
adb -s "$SERIAL" install "$WORK/fixture.apk"
# Only disposable offline emulator. Do not disable real users' browsers.
adb -s "$SERIAL" shell pm disable-user --user 0 com.android.chrome
adb -s "$SERIAL" shell cmd package resolve-activity --brief -a android.intent.action.VIEW -d https://colab.research.google.com/github/StrategyG/RusaAi | grep -F id.rusaai.qc.colab
