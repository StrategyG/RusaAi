#!/usr/bin/env bash
# Only for a disposable RC7 emulator. Synthetic store records only.
set -euo pipefail
ad(){ timeout 540 adb -s emulator-5556 "$@" </dev/null; }
d(){ ad shell "$@"; }
p=id.rusaai.ondevice.bisnis.rc160g
component=$p/id.rusaai.ondevice.MainActivity
test "$(d getprop ro.kernel.qemu|tr -d '\r')" = 1
test "$(d settings get global airplane_mode_on | tr -d '\r')" = 1
d dumpsys connectivity |grep -i 'Active default network: none'
test -f work/install7.log
grep -q "Installed sha256: $(cut -d' ' -f1 proof7/APK.sha256)" work/install7.log
run(){
  stage=$1
  echo "START $stage"; date -Is
  ad shell am instrument -w -e flow "$stage" dev.rusaui.restartseven/.Smoke |tee "work/qc-$stage-$marker.log"
  grep -q "PASS $stage " "work/qc-$stage-$marker.log"
  sleep 1
}
start(){
  d am start -W -n "$component"
  sleep 4
  d pidof "$p"
}
cold(){
  before=$(d pidof "$p"|tr -d '\r')
  test -n "$before"
  d am force-stop "$p"
  sleep 2
  if d pidof "$p" >/dev/null;then echo 'FAIL process stop';exit 1;fi
  start
  after=$(d pidof "$p"|tr -d '\r')
  test -n "$after";test "$before" != "$after"
  echo "PID $before to $after: restart verified"
}
marker="${1:-initial}"
shift || true
for act in "$@";do
  case "$act" in
    harness) ad install --streaming androidqa7/harness/test-only.apk;;
    pause) d input keyevent 3; sleep 4; start;;
    cold) cold;;
    start) start;;
    *) run "$act";;
  esac
done
date -Is
test "$(d settings get global airplane_mode_on|tr -d '\r')" = 1
d dumpsys connectivity |grep -i 'Active default network: none'
d pidof "$p"
echo "FINISHED $marker"

