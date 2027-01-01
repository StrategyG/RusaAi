#!/usr/bin/env bash
set -eu
ad(){ timeout 1300 adb -s emulator-5556 "$@" </dev/null; }
d(){ ad shell "$@"; }
p=id.rusaai.ondevice.bisnis.rc160g
date -Is
for i in $(seq 1 250);do if adb devices|grep -q 'emulator-5556.*device' && [ "$(d getprop sys.boot_completed|tr -d '\r')" = 1 ];then break;fi;sleep 3;done
test "$(d getprop sys.boot_completed|tr -d '\r')" = 1
test "$(d getprop ro.kernel.qemu|tr -d '\r')" = 1
d 'getprop ro.build.version.release; getprop ro.product.cpu.abilist;getprop ro.dalvik.vm.native.bridge'
d 'settings put global window_animation_scale 0;settings put global transition_animation_scale 0;settings put global animator_duration_scale 0;settings put system screen_off_timeout 3600000;input keyevent 82'
d 'cmd connectivity airplane-mode enable;svc wifi disable;svc data disable' || true
sleep 4
d 'settings get global airplane_mode_on;dumpsys connectivity|grep -i "active default network"'
for i in $(seq 1 900);do if test -f work/final.ready;then break;fi;sleep 2;done
test -f work/final.ready
sha256sum -c proof7/APK.sha256
date -Is
test -z "$(d pm list packages "$p" |tr -d '\r')"
ad install --streaming RusaAi-Bisnis-3.61-RC7-arm64.apk
date -Is
d dumpsys package "$p" |grep -E 'versionName=|versionCode=|primaryCpuAbi=|targetSdk='
base=$(d pm path "$p"|sed 's/^package://'|tr -d '\r')
test -n "$base"
digest=$(d sha256sum "$base"|cut -d' ' -f1)
echo "Installed sha256: $digest"
test "$digest" = "$(cut -d' ' -f1 proof7/APK.sha256)"
test "$(d settings get global airplane_mode_on|tr -d '\r')" = 1
d dumpsys connectivity |grep -i "Active default network: none"
d am start -W -n "$p/id.rusaai.ondevice.MainActivity"
for i in $(seq 1 28);do
 if d dumpsys window|grep -E "mCurrentFocus=.*rc160g/.*MainActivity"; then break;fi
 sleep 3
done
d pidof "$p"
date -Is
