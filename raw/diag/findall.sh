#!/system/bin/sh
for root in /system_ext /odm /vendor /product /system /mnt/mp /mnt/ms /mnt/mb; do
  echo "== $root =="
  find "$root" -maxdepth 4 \( -iname '*ims*' -o -iname '*volte*' -o -iname '*vonr*' \) 2>/dev/null | head -40
done
