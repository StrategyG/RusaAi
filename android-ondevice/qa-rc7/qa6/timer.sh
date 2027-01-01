#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=3"
cp_="out:$(printf '%s:' rob/*.jar)compatible.jar:app.jar:jars/android-all-15-robolectric-12650502.jar"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -encoding UTF-8 -d out -cp "$cp_" TimerProbe.java
java -Drobolectric.usePreinstrumentedJars=false -Drobolectric.dependency.dir="$PWD/jars" -Xmx2600m -cp "$cp_" org.junit.runner.JUnitCore id.rusaai.ondevice.TimerProbe
