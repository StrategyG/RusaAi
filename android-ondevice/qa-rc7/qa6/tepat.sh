#!/usr/bin/env bash
# After ulang.sh; local JVM test on translated DEX, no device or network.
set -eu
cd "$(dirname "$0")"
cp_="out:compatible.jar:app.jar:jars/android-all-15-robolectric-12650502.jar"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -encoding UTF-8 -d out -cp "$cp_" ../../test/BantuTepatTest.java
java -Xmx512m -XX:ActiveProcessorCount=2 -cp "$cp_" id.rusaai.ondevice.BantuTepatTest
