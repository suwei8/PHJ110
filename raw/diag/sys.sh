#!/system/bin/sh
echo "== sys tree ==="
ls -la /mnt/sys/system /mnt/sys/system_ext 2>/dev/null | head -30
echo "== ims apks ==="
find /mnt/sys -maxdepth 6 -iname '*.apk' 2>/dev/null | grep -iE 'ims|volte|rcs|tele|phone|carrier'
echo "== dirs with ims ==="
find /mnt/sys -maxdepth 5 -iname '*ims*' -o -maxdepth 5 -iname '*volte*' 2>/dev/null | head -40
echo "== framework ims jars =="
find /mnt/sys -maxdepth 6 -iname '*ims*' -o -maxdepth 6 -iname '*.jar' 2>/dev/null | grep -i ims | head
echo "== system_ext priv-app ==="
ls /mnt/sys/system_ext/priv-app 2>/dev/null
echo "== system priv-app ==="
ls /mnt/sys/system/priv-app 2>/dev/null
echo "== system app ==="
ls /mnt/sys/system/app 2>/dev/null
