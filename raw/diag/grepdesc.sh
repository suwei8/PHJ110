#!/system/bin/sh
echo "== recursive grep for imsa descriptor"
grep -r -a -l 'vendor.mediatek.hardware.imsa' /vendor/lib64 /vendor/lib /vendor/bin /odm /system_ext /vendor/etc 2>/dev/null | head -20
echo "== recursive grep for IImsa"
grep -r -a -l 'IImsa' /vendor/lib64 /vendor/lib /vendor/bin /odm /system_ext 2>/dev/null | head -20
echo "== grep clientapi descriptor"
grep -r -a -l 'vendor.mediatek.hardware.clientapi' /vendor /odm /system_ext 2>/dev/null | head -20
echo "== grep rcs descriptor"
grep -r -a -l 'vendor.mediatek.hardware.rcs' /vendor /odm /system_ext 2>/dev/null | head -20
echo "== done"
