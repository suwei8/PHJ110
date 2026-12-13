#!/system/bin/sh
echo "== bigball root =="
ls /mnt/mb
for d in app priv-app plugin overlay; do
  echo "== $d =="
  ls /mnt/mb/$d 2>/dev/null | grep -iE 'ims|volte|tele|phone|carrier'
done
echo "== applist =="
grep -iE 'ims|volte' /mnt/mb/applist 2>/dev/null | head -20
echo "== build.prop =="
grep -iE 'ims|volte' /mnt/mb/build.prop 2>/dev/null
