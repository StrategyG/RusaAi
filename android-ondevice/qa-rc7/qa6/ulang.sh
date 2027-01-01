#!/usr/bin/env bash
# From qa6/ (bash ulang.sh). Java 21, python3 (with reportlab), unzip, sha256sum,
# dex-tools-v2.4/ and official Maven deps under rob/ and jars/ required.
set -euo pipefail
cd "$(dirname "$0")"
( cd .. && sha256sum -c proof7/APK.sha256 )
python3 gen.py
set -e; mkdir -p out/com/android/tools
apk=$(realpath ../RusaAi*RC7*.apk)
cat >out/com/android/tools/test_config.properties <<EOF
android_resource_apk=$apk
android_custom_package=id.rusaai.ondevice
android_merged_manifest=$PWD/testmanifest.xml
EOF
sed -e 's/${appLabel}/RusaAi Bisnis RC7/g;s/${applicationId}/id.rusaai.ondevice.bisnis.rc160g/g' ../../app/src/main/AndroidManifest.xml > testmanifest.xml
python3 - <<'PY'
import zipfile,glob,hashlib
with zipfile.ZipFile(glob.glob('../RusaAi*RC7*.apk')[0]) as apk,zipfile.ZipFile('target.apk','w') as dex:
 for n in apk.namelist():
  if n.endswith('.dex'):
   b=apk.read(n);print(n,hashlib.sha256(b).hexdigest());dex.writestr(n,b)
PY
dex-tools-v2.4/d2j-dex2jar.sh -f target.apk -o app.jar > dex.log 2>&1; tail -c 370 dex.log

java -m jdk.compiler/com.sun.tools.javac.Main -cp "$(printf '%s:' rob/asm*.jar)" Frames.java FixAsm.java
java -cp ".:rob/*:app.jar:jars/*" Frames >frames.log
python3 jvmversion.py
java -cp ".:rob/*" FixAsm
cp_="out:$(printf '%s:' rob/*.jar)compatible.jar:app.jar:jars/android-all-15-robolectric-12650502.jar"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -encoding UTF-8 -d out -cp "$cp_" DriveTest.java PanelRumusTest.java QcRc3.java EditLinkTest.java ApiGuardTest.java TokoTest.java
java -Drobolectric.usePreinstrumentedJars=false -Drobolectric.dependency.dir="$PWD/jars" -Xmx3100m -cp "$cp_" org.junit.runner.JUnitCore id.rusaai.ondevice.TokoTest id.rusaai.ondevice.PanelRumusTest id.rusaai.ondevice.QcRc3 id.rusaai.ondevice.EditLinkTest id.rusaai.ondevice.ApiGuardTest

