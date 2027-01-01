#!/usr/bin/env bash
# Disposable test harness only. No production key.
set -eu
test -n "$ANDROID_HOME"
export PATH="$ANDROID_HOME/build-tools/35.0.0:$PATH"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cp harness/{AndroidManifest.xml,Smoke.java} "$scratch/"
output="$PWD/harness/test-only.apk"
set -e
cd "$scratch"; mkdir -p obj
sdk="$ANDROID_HOME/platforms/android-35/android.jar"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -source 8 -target 8 -bootclasspath "$sdk" -cp "$sdk" -d obj Smoke.java
d8 --lib "$sdk" --min-api 26 --output ./ obj/dev/rusaui/restartseven/Smoke.class
aapt package -f -M AndroidManifest.xml -I "$sdk" -F notsigned.apk
aapt add notsigned.apk classes.dex
zipalign -f 4 notsigned.apk aligned.apk
if [ ! -f temp-sign.p12 ]; then keytool -genkeypair -alias selftest -keyalg RSA -validity 7 -keystore temp-sign.p12 -storepass localtest -keypass localtest -dname CN=TemporaryEmulatorTest;fi
apksigner sign --ks temp-sign.p12 --ks-pass pass:localtest --out test-only.apk aligned.apk
apksigner verify test-only.apk; aapt dump badging test-only.apk | head -4
cp test-only.apk "$output"

