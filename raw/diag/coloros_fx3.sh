#!/system/bin/sh
echo "== AT> uplink frequency =="
logcat -b all -d -v time | grep -E 'AT> ' | sed -E 's/.*AT> //' | sort | uniq -c | sort -rn | head -60
echo "== AT> dial/ims raw =="
logcat -b all -d -v time | grep -E 'AT> ' | grep -iE 'ATD|EIMSD|EIMSCFG|EIMSPDN|EIMSRCS|ESIP|CHLD|CLCC|CIREG' | head -80
echo "== tail AT> + ESIPCPI =="
logcat -b all -d -v time | grep -E 'AT[<>] ' | tail -60
echo "== services =="
service list | grep -iE 'mtkIms|phoneEx|telephony|oplus'
echo "== package ims =="
dumpsys package com.mediatek.ims | grep -E 'versionName|targetSdk|sharedUserId|codePath|versionCode|primaryCpuAbi|flags=' | head -20
echo "== ims apns =="
grep -n -B10 -A4 'type="ims"' /system/etc/apns-conf.xml | grep -E 'carrier=|mcc=|mnc=|apn=|type=|protocol' | head -80
