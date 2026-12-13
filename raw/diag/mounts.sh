#!/system/bin/sh
mount | grep -E '/mnt/(mh|mpl|mp|ms|mb|sys)'
for d in /mnt/mh /mnt/mpl /mnt/mp /mnt/ms /mnt/mb; do
  echo "== $d  top:$(ls $d 2>/dev/null | wc -l) priv:$(ls $d/priv-app 2>/dev/null | wc -l) app:$(ls $d/app 2>/dev/null | wc -l)"
  ls $d/priv-app 2>/dev/null | head -8
  ls $d/app 2>/dev/null | head -8
done
