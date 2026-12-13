#!/system/bin/sh
echo "== system_ext on device"
ls /system_ext | head -20
echo "-- build prop"
grep -iE 'fingerprint|oplus|coloros' /system_ext/build.prop 2>/dev/null | head
echo "== odm on device"
ls /odm | head -20
echo "== current super slots"
ls -l /dev/block/mapper 2>/dev/null | head -30
echo "== getprop ro.build.fingerprint"
getprop ro.build.fingerprint
getprop ro.system_ext.build.fingerprint
