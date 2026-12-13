#!/system/bin/sh
# ims_probe.sh -- 一次性抓取 IMS / VoLTE 相关运行时证据
# 用法（设备已 root）:
#   adb push scripts/ims_probe.sh /data/local/tmp/ims_probe.sh
#   adb shell "su -c 'sh /data/local/tmp/ims_probe.sh > /data/local/tmp/ims_probe.txt 2>&1'"
#   adb pull /data/local/tmp/ims_probe.txt
# 无 root 时也能跑，只是读不到部分 logcat/属性。

echo "===== ims_probe $(date) ====="
echo "--- build ---"
getprop ro.build.display.id
getprop ro.build.version.release
getprop ro.vndk.version
getprop ro.boot.flash.locked

echo "--- IMS props ---"
getprop | grep -iE 'ims|volte|vonr|vowifi|rcs|mims' | sort

echo "--- dynamic IMS switch ---"
getprop persist.vendor.mtk_dynamic_ims_switch
getprop persist.vendor.mtk.volte.enable
getprop persist.vendor.mtk.vonr.enable
getprop gsm.ims.type0
getprop vendor.ims.eims.pdn.info

echo "--- IMS / RIL processes ---"
ps -A | grep -iE 'ims|mtkfusionrild|rild|phone'

echo "--- lshal (radio/ims) ---"
lshal 2>/dev/null | grep -iE 'radio|ims|atci'

echo "--- binder services ---"
service list 2>/dev/null | grep -iE 'ims|telephony|mtkradio|phoneEx|radio'

echo "--- /dev/socket ---"
ls -l /dev/socket 2>/dev/null | grep -iE 'atci|ril|md|ims'

echo "--- /dev nodes ---"
ls -l /dev 2>/dev/null | grep -iE 'atci|ccci|md'

echo "--- APN (telephony db) ---"
content query --uri content://telephony/carriers --projection name,apn,type,protocol,current 2>/dev/null | grep -iE 'ims|46001|46009' | head -40

echo "--- apns-conf ims entries ---"
grep -iE 'type="[^"]*ims' /system/etc/apns-conf.xml /vendor/etc/apns-conf.xml 2>/dev/null | head -20

echo "--- data connection / pcscf ---"
dumpsys telephony.registry 2>/dev/null | grep -iE 'pcscf|ims|ApnSetting|DataConnection' | tail -60

echo "--- telephony IMS service state ---"
dumpsys telephony.registry 2>/dev/null | grep -iE 'mIms|ImsPhoneCallTracker|mImsService' | head -30

echo "--- IMS service dump ---"
dumpsys activity services com.mediatek.ims 2>/dev/null | head -40

echo "--- AT log (last 400 IMS lines) ---"
logcat -b all -d -s AT:* 2>/dev/null | grep -iE 'EIMS|ESIP|CIREG|EAPNACT|ATD' | tail -400

echo "--- radio log (IMS keywords) ---"
logcat -b radio -d 2>/dev/null | grep -iE 'EIMSPDN|EIMSCFG|EIMSRCS|EIMSPDIS|ESIPCPI|ESIPREGINFO|EIMSREGURI|isCarrierConfigSupport|turnOnIms|setFeatureValue' | tail -200
logcat -b main -d 2>/dev/null | grep -iE 'MtkImsManager|ImsConfigImpl|MMTELFEATURE|ImsService' | tail -200

echo "===== done ====="
