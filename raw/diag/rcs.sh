#!/system/bin/sh
echo "== init rc list =="
ls /vendor/etc/init | grep -iE 'volte|rcs|ims|clientapi'
for f in /vendor/etc/init/*volte* /vendor/etc/init/*rcs* /vendor/etc/init/*ims* /vendor/etc/init/*clientapi*; do
  [ -f "$f" ] || continue
  echo "---- $f"
  cat "$f"
done
