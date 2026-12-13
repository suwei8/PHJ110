#!/system/bin/sh
echo "== stock system vintf dir"
ls -l /mnt/sys/system/etc/vintf
echo "== stock system vintf/manifest dir"
ls -l /mnt/sys/system/etc/vintf/manifest 2>/dev/null
echo "== grep stock vintf manifests for ims"
grep -rn -iE 'imsa|mediatek\.hardware\.(rcs|clientapi|imsa)|oplus\.hardware\.ims' /mnt/sys/system/etc/vintf 2>/dev/null
echo "== stock system manifest.xml head"
head -40 /mnt/sys/system/etc/vintf/manifest.xml 2>/dev/null
echo "== stock service definitions in init rc"
grep -rn -iE '^service .*(ims|rcs|volte)' /mnt/sys/system/etc/init /mnt/sys/system/etc/init/hw 2>/dev/null
echo "== stock system bin names"
ls /mnt/sys/system/bin | grep -iE 'ims|rcs|volte|radio'
echo "== stock system bin/hw"
ls /mnt/sys/system/bin/hw 2>/dev/null
echo "== system_ext bin/init"
ls /mnt/sys/system_ext/bin 2>/dev/null | grep -iE 'ims|rcs|volte|radio'
ls /mnt/sys/system_ext/etc/init 2>/dev/null
grep -rn -iE 'ims|rcs|volte' /mnt/sys/system_ext/etc/init 2>/dev/null | head -30
echo "== full find system+ext"
find /mnt/sys/system /mnt/sys/system_ext \( -iname '*ims*' -o -iname '*rcs*' -o -iname '*volte*' \) 2>/dev/null | grep -viE '\.(vdex|oat|art|odex)$' | head -100
echo "== permissions files"
ls /mnt/sys/system/etc/permissions | grep -iE 'ims|rcs|telephony'
echo "== ImsService dir"
ls -l /mnt/sys/system/priv-app/ImsService
