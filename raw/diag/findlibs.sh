#!/system/bin/sh
for d in /vendor /odm /system_ext /mnt/sys /mnt/mp /mnt/ms /mnt/mb /mnt/mb2; do
  echo "== $d"
  find "$d" \( -name 'libvolte*' -o -name 'librcs*' -o -name 'libims*' -o -name '*volte*core*' \) 2>/dev/null | head -20
done
echo "== mounts"
mount | grep -E '/mnt/(sys|mp|ms|mb)'
