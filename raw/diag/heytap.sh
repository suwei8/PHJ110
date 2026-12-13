#!/system/bin/sh
for pair in "mh:/data/local/tmp/my_heytap.img" "mpl:/data/local/tmp/my_preload.img"; do
  mnt=${pair%%:*}; img=${pair##*:}
  mkdir -p /mnt/$mnt
  mount | grep -q " /mnt/$mnt " || { mount -t erofs -o ro,loop "$img" /mnt/$mnt || mount -t ext4 -o ro,loop "$img" /mnt/$mnt; }
  echo "== $mnt mounted: $(mount | grep -c " /mnt/$mnt ")"
done
echo "== roots"
ls /mnt/mh | head -20
ls /mnt/mpl | head -20
echo "== ims-ish names"
find /mnt/mh /mnt/mpl \( -iname '*ims*' -o -iname '*rcs*' -o -iname '*volte*' -o -iname '*clientapi*' \) 2>/dev/null | head -40
echo "== grep imsa descriptor"
grep -r -a -l 'vendor.mediatek.hardware.imsa' /mnt/mh /mnt/mpl 2>/dev/null | head -10
echo "== grep oplus ims"
grep -r -a -l 'vendor.oplus.hardware.ims' /mnt/mh /mnt/mpl 2>/dev/null | head -10
echo "== grep oplusimsradio"
grep -r -a -l 'oplusimsradio' /mnt/mh /mnt/mpl 2>/dev/null | head -10
echo "== priv-app names with tel/ims"
for d in /mnt/mh/priv-app /mnt/mh/app /mnt/mpl/priv-app /mnt/mpl/app; do
  [ -d "$d" ] || continue
  echo "--- $d"
  ls "$d" | grep -iE 'ims|rcs|volte|tel|dial|message|mms'
done
