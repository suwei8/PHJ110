#!/system/bin/sh
echo "== EIMS/ESIP AT count =="
logcat -b all -d -v brief | grep -E 'AT[<>] ' | grep -icE 'EIMS|ESIP'
echo "== AT ims lines (head 100) =="
logcat -b all -d -v brief | grep -E 'AT[<>] ' | grep -iE 'EIMS|ESIP|CIREG|CGDCONT|CGCONTRDP|CGACT' | head -100
echo "== IMS framework tag logs =="
logcat -b all -d -v brief | grep -iE 'MtkImsService|ImsResolver|ImsServiceController|MtkImsManager|ImsRegistration|ImsPhoneCallTracker' | head -60
echo "== APN unicom entries =="
grep -n -A14 '<apn carrier="[^"]*"' /system/etc/apns-conf.xml | grep -iE '46001|46009' -A14 | head -80
echo "== APN entries with type ims =="
grep -n -B6 -A8 'ims' /system/etc/apns-conf.xml | grep -iE 'apn carrier|apn=|type=|mcc|mnc' | head -80
echo "== pkg info =="
dumpsys package com.mediatek.ims | grep -E 'versionName|targetSdk|sharedUserId|codePath|primaryCpuAbi|versionCode'
echo "== proc status =="
cat /proc/7023/cmdline; echo
grep -E 'Uid|Gid|Groups' /proc/7023/status
echo "== ims init services =="
getprop | grep -iE 'init.svc.*(ims|rcs|clientapi)'
echo "== dumpsys mtkIms =="
dumpsys mtkIms 2>&1 | head -40
