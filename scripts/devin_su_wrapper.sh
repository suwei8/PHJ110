#!/system/bin/sh
# Devin CLI launcher for Termux (normal app-uid and Magisk su environments).
# Magisk su resets PATH (Termux bin removed) and HOME=/ , so fix env here.
# Installed to: $PREFIX/bin/devin (Termux), /sbin/devin (su PATH, tmpfs),
# and /mnt/scratch/overlay/system/upper/product/bin/devin which appears at
# /product/bin/devin (su PATH) after every boot via the persistent scratch
# overlay — the Magisk module post-fs-data mechanism proved unreliable on
# this device (see docs/12 section 13).
case "${HOME:-}" in
  ""|"/"|"/root") HOME=/data/data/com.termux/files/home ;;
esac
export HOME
export PREFIX=/data/data/com.termux/files/usr
export TMPDIR=/data/data/com.termux/files/usr/tmp
export SSL_CERT_FILE=$PREFIX/etc/tls/cert.pem
export PATH=$PREFIX/bin:$PREFIX/bin/applets:$PATH
mkdir -p "$TMPDIR" "$HOME/.local/share/devin" "$HOME/.config/devin" "$HOME/.cache/devin" 2>/dev/null || true
if [ "$(id -u)" = "0" ]; then
  TUID=$(stat -c %u /data/data/com.termux 2>/dev/null || echo 10185)
  chown $TUID:$TUID "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/devin" \
    "$HOME/.config" "$HOME/.config/devin" "$HOME/.cache" "$HOME/.cache/devin" 2>/dev/null || true
fi
exec $PREFIX/libexec/devin-real "$@"
