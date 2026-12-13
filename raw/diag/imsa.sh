#!/system/bin/sh
echo "== lshal mediatek/imsa"
lshal 2>/dev/null | grep -iE 'mediatek|imsa|clientapi|rcs'
echo "== so with imsa string"
for f in /vendor/lib64/*.so /vendor/lib/*.so /odm/lib64/*.so /odm/lib/*.so; do
  [ -f "$f" ] || continue
  n=$(grep -a -c 'vendor.mediatek.hardware.imsa' "$f" 2>/dev/null)
  if [ -n "$n" ] && [ "$n" != "0" ]; then echo "$f $n"; fi
done
echo "== so with imsa plain"
for f in /vendor/lib64/*.so /vendor/lib/*.so /odm/lib64/*.so /odm/lib/*.so; do
  [ -f "$f" ] || continue
  n=$(grep -a -c 'IImsa' "$f" 2>/dev/null)
  if [ -n "$n" ] && [ "$n" != "0" ]; then echo "$f $n"; fi
done
echo "== props imsa"
getprop | grep -iE 'imsa|md_ims|dynamic_ims'
echo "== mtkfusionrild maps"
grep -E 'imsa|ril|ims' /proc/$(pidof mtkfusionrild)/maps | awk '{print $6}' | sort -u | head -40
