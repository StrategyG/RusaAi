#!/bin/bash
set -euo pipefail
cd ~/workspace/rusaai-ondevice
SDK=$PWD/sdk; BT=$SDK/build-tools/35.0.0; AJ=$SDK/platforms/android-35/android.jar
M=$PWD/manual; rm -rf $M/work; mkdir -p $M/work/classes $M/work/dex $M/work/apk/lib/arm64-v8a
cd $M/work
unzip -qo $M/deps/tasks-genai-0.10.29.aar -d genai
unzip -qo $M/deps/tasks-core-0.10.29.aar -d core
cp genai/jni/arm64-v8a/libllm_inference_engine_jni.so apk/lib/arm64-v8a/
CP="$AJ:genai/classes.jar:core/classes.jar:$M/deps/guava.jar:$M/deps/protobuf-javalite.jar:$M/deps/annotation.jar"
javac -encoding UTF-8 -source 17 -target 17 -cp "$CP" -d classes ../../app/src/main/java/id/rusaai/ondevice/MainActivity.java
jar cf app.jar -C classes .
$BT/d8 --release --min-api 26 --lib $AJ --output dex app.jar genai/classes.jar core/classes.jar $M/deps/guava.jar $M/deps/protobuf-javalite.jar $M/deps/annotation.jar $M/deps/failureaccess.jar $M/deps/jsr305.jar $M/deps/checker.jar $M/deps/errorprone.jar $M/deps/j2objc.jar $M/deps/listenablefuture.jar
cp dex/classes*.dex apk/
$BT/aapt2 compile --dir ../../app/src/main/res -o res.zip
$BT/aapt2 link -o base.apk -I $AJ --manifest ../../app/src/main/AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 35 --version-code 2 --version-name 1.1-ondevice res.zip
cd apk && unzip -qo ../base.apk && zip -q -0 ../unsigned.apk resources.arsc lib/arm64-v8a/libllm_inference_engine_jni.so && zip -qr ../unsigned.apk . -x resources.arsc -x lib/arm64-v8a/libllm_inference_engine_jni.so && cd ..
$BT/zipalign -f -P 16 4 unsigned.apk aligned.apk
if [ ! -f $M/debug.keystore ]; then keytool -genkeypair -keystore $M/debug.keystore -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=RusaAi Debug,O=RusaAi,C=ID" >/dev/null 2>&1; fi
$BT/apksigner sign --ks $M/debug.keystore --ks-pass pass:android --key-pass pass:android --out $M/RusaAi-OnDevice-1.1.apk aligned.apk
$BT/apksigner verify --verbose --print-certs $M/RusaAi-OnDevice-1.1.apk
ls -lh $M/RusaAi-OnDevice-1.1.apk; sha256sum $M/RusaAi-OnDevice-1.1.apk
$BT/aapt2 dump badging $M/RusaAi-OnDevice-1.1.apk | head -8
unzip -l $M/RusaAi-OnDevice-1.1.apk
