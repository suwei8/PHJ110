#!/system/bin/sh
echo "== stock system init refs"
grep -r -n -iE 'volte|rcs_ua|rcs_volte|clientapi|imsa' /mnt/sys/system/etc/init /mnt/sys/system/etc/init/hw 2>/dev/null | head -40
echo "== stock build.prop ims/volte/rcs"
for f in /mnt/sys/system/build.prop /mnt/sys/system/etc/build.prop /mnt/sys/vendor/build.prop /mnt/mp/build.prop /mnt/ms/build.prop /mnt/mb/build.prop; do
  [ -f "$f" ] || continue
  echo "--- $f"
  grep -iE 'volte|rcs|clientapi|ims|optr|operator' "$f"
done
echo "== my_product vendor dir"
ls /mnt/mp/vendor 2>/dev/null | head
echo "== system_ext build.prop"
grep -iE 'volte|rcs|ims|optr' /mnt/sys/system_ext/build.prop 2>/dev/null
