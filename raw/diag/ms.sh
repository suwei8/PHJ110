#!/system/bin/sh
echo "== app =="
ls /mnt/ms/app
echo "== priv-app =="
ls /mnt/ms/priv-app
echo "== plugin =="
ls /mnt/ms/plugin
echo "== applist ims/volte =="
grep -iE 'ims|volte' /mnt/ms/applist 2>/dev/null | head -30
echo "== build.prop ims/volte =="
grep -iE 'ims|volte' /mnt/ms/build.prop
echo "== etc =="
ls /mnt/ms/etc
