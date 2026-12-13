#!/system/bin/sh
# post-fs-data: bind-mount patched libmtk-ril.so (AT+EAIC=2) before rild starts.
echo "ran $(date)" > /data/local/tmp/eaic_postfs.log
MOD=/data/adb/modules/mtk_eaic_fix/system/vendor/lib64/libmtk-ril.so
DST=/vendor/lib64/libmtk-ril.so
if [ -f "$MOD" ]; then
  mount --bind "$MOD" "$DST" && echo "bound $(date)" >> /data/local/tmp/eaic_postfs.log
fi
