#!/system/bin/sh
echo "== find imsa/ims/rcs by name"
find /vendor /odm /system_ext \( -iname '*imsa*' -o -iname '*ims*' -o -iname '*rcs*' -o -iname '*clientapi*' \) 2>/dev/null | head -60
echo "== stock system priv-app ims"
ls /mnt/sys/system/priv-app | grep -iE 'ims|rcs|dial|tele'
echo "== stock system ext"
ls /mnt/ms 2>/dev/null | head
echo "== grep imsa in stock jars/apks (names)"
grep -a -l 'vendor.mediatek.hardware.imsa' /mnt/sys/system/framework/*.jar /mnt/sys/system/priv-app/ImsService/*.apk 2>/dev/null
echo "== apk native lib dirs"
unzip -l /mnt/sys/system/priv-app/ImsService/ImsService.apk 2>/dev/null | grep -iE 'lib/|\.so' | head
echo "== ro properties for ims transport"
getprop | grep -iE 'vtservice|vtservice_hidl|mtk_ims|ims_support|native_ims'
