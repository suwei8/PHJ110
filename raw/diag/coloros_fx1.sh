#!/system/bin/sh
echo "===== ID / ROOT ====="
id
which su
su -c id 2>&1 | head -3

echo "===== FINGERPRINT ====="
getprop ro.build.fingerprint
getprop ro.build.version.release
getprop ro.build.type

echo "===== APN: ims entries ====="
content query --uri content://telephony/carriers 2>&1 | grep -iE 'ims|46001|unicom' | head -50

echo "===== APN files ====="
ls -l /system/etc/apns-conf.xml /my_product/etc/apns-conf.xml /odm/etc/apns-conf.xml /my_stock/etc/apns-conf.xml 2>&1

echo "===== STOCK SYSTEM IMS FILES ====="
echo "-- /system/priv-app"
ls /system/priv-app | grep -iE 'ims|rcs|phone|tele|mtk|oplus'
echo "-- /system/app"
ls /system/app | grep -iE 'ims|rcs|phone|tele|mtk|oplus'
echo "-- /system/framework"
ls /system/framework | grep -iE 'ims|rcs|mtk|oplus'
echo "-- /system/etc/permissions"
ls /system/etc/permissions | grep -iE 'ims|rcs|mtk|oplus'
echo "-- /system/etc/init"
ls /system/etc/init | grep -iE 'ims|rcs|mtk|oplus'
echo "-- /system_ext/priv-app"
ls /system_ext/priv-app 2>/dev/null | grep -iE 'ims|rcs|phone|tele|mtk|oplus'
echo "-- /system_ext/etc/permissions"
ls /system_ext/etc/permissions 2>/dev/null | grep -iE 'ims|rcs|mtk|oplus'

echo "===== VENDOR / ODM IMS FILES ====="
echo "-- /vendor/bin"
ls /vendor/bin | grep -iE 'ims|rcs|volte'
echo "-- /vendor/bin/hw"
ls /vendor/bin/hw | grep -iE 'ims|rcs|radio|oplus'
echo "-- /vendor/etc/init"
ls /vendor/etc/init | grep -iE 'ims|rcs|radio'
echo "-- /vendor/lib64"
ls /vendor/lib64 | grep -iE 'ims|rcs|volte|clientapi'
echo "-- /odm/bin/hw"
ls /odm/bin/hw 2>/dev/null
echo "-- /odm/etc/init"
ls /odm/etc/init 2>/dev/null | grep -iE 'ims|rcs|radio'
echo "-- /odm/lib64"
ls /odm/lib64 2>/dev/null | grep -iE 'ims|rcs|volte'

echo "===== RUNNING SERVICE NAMES ====="
dumpsys -l 2>/dev/null | grep -iE 'ims|rcs|telephony|phone'

echo "===== LSHAL radio/ims ====="
lshal 2>/dev/null | grep -iE 'radio|ims|rcs|clientapi'

echo "===== PROPS ims/volte/rcs ====="
getprop | grep -iE 'ims|volte|rcs|clientapi|optr|operator|vonr|eims'

echo "===== DUMPSYS isms ====="
dumpsys isms 2>/dev/null | head -80

echo "===== TELEPHONY.REGISTRY IMS ====="
dumpsys telephony.registry 2>/dev/null | grep -iE 'Ims|ims_|pcscf|PCSCF|VoLTE|VoNR|REGISTRATION' | head -60

echo "===== CARRIER CONFIG IMS ====="
dumpsys carrier_config 2>/dev/null | grep -iE 'ims|volte|vonr' | head -40

echo "===== SETTINGS ====="
settings get global volte_vt_enabled 2>&1
settings get global enhanced_4g_lte_on 2>&1
settings list global 2>/dev/null | grep -iE 'ims|volte' | head -20

echo "===== AT UPLINK/DOWNLINK IMS ====="
logcat -d -b all -v brief 2>/dev/null | grep -E 'AT[<>] ' | grep -iE 'EIMS|ESIP|CIREG|CGDCONT|CGCONTRDP|CGACT|EIP|EIMSV|EIMSR' | tail -120

echo "===== DONE ====="
