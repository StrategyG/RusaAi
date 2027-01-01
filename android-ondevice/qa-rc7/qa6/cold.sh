#!/usr/bin/env bash
set -eu
umask 077
cd "$(dirname "$0")"
cp_="out:compatible.jar:app.jar:jars/android-all-15-robolectric-12650502.jar"
java -m jdk.compiler/com.sun.tools.javac.Main -proc:none -encoding UTF-8 -d out -cp "$cp_" ColdBook.java
tmp=$(mktemp -d)
trap 'python3 -c "import sys,shutil;shutil.rmtree(sys.argv[1])" "$tmp"' EXIT
for phase in create rotate restore verify; do java -Xmx256m -cp "$cp_" id.rusaai.ondevice.ColdBook "$tmp" "$phase";done
