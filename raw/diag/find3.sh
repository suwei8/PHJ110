#!/system/bin/sh
echo "=== bins with clientapi_hal_service ==="
grep -a -l 'clientapi_hal_service' /vendor/bin/* /vendor/bin/hw/* /odm/bin/* /odm/bin/hw/* /system_ext/bin/* /system_ext/bin/hw/* 2>/dev/null
echo "=== bins with IClientapi ==="
grep -a -l 'IClientapi' /vendor/bin/* /vendor/bin/hw/* /odm/bin/* /odm/bin/hw/* /system_ext/bin/* 2>/dev/null
echo "=== bins with oplus.hardware.ims ==="
grep -a -l 'oplus.hardware.ims' /vendor/bin/* /vendor/bin/hw/* /odm/bin/* /odm/bin/hw/* /system_ext/bin/* 2>/dev/null
echo "=== odm bin hw ==="
ls /odm/bin/hw 2>/dev/null
echo "=== vendor bin hw ==="
ls /vendor/bin/hw 2>/dev/null
echo "=== props clientapi/rcs ==="
getprop | grep -iE 'clientapi|rcs_ua|rcsua|oplus.*ims|ims.*oplus'
echo "=== vendor prop files ==="
grep -rn -iE 'clientapi|rcs_ua|rcsua' /vendor/etc/*.prop /vendor/build.prop /odm/build.prop /odm/etc/*.prop /system_ext/etc/*.prop 2>/dev/null | head
echo "=== ps all ims ==="
ps -A -o USER,PID,NAME,ARGS 2>/dev/null | grep -iE 'ims|rcs|volte'
