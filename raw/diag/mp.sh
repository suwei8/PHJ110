#!/system/bin/sh
echo "== app =="
ls /mnt/mp/app
echo "== plugin? =="
ls /mnt/mp/plugin /mnt/mp/priv-app 2>/dev/null
echo "== build.prop ims/volte =="
grep -iE 'ims|volte' /mnt/mp/build.prop
echo "== applist ims =="
grep -iE 'ims|volte' /mnt/mp/applist 2>/dev/null | head -30
echo "== etc list =="
ls /mnt/mp/etc
