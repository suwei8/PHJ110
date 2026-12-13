#!/system/bin/sh
for d in /mnt/sys/system /mnt/mp /mnt/ms /mnt/mb /mnt/sys/system_ext; do
  echo "== $d applist containing ims/rcs"
  if [ -f "$d/applist" ]; then grep -iE 'ims|rcs|volte' "$d/applist" | head -20; fi
done
echo "== priv-app dirs"
for d in /mnt/sys/system/priv-app /mnt/mp/priv-app /mnt/ms/priv-app /mnt/mb/priv-app /mnt/sys/system/app /mnt/mp/app /mnt/mb/app; do
  [ -d "$d" ] || continue
  echo "--- $d"
  ls "$d" | grep -iE 'ims|rcs|volte|tel'
done
echo "== grep oplus ims package in my_* priv-app manifests (names only)"
ls /mnt/mp/priv-app | head -30
