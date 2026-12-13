#!/system/bin/sh
# Devin CLI launcher for Termux (normal app-uid and Magisk su environments).
# Magisk su resets PATH (Termux bin removed) and HOME=/ , so fix env here.
# Installed to: $PREFIX/bin/devin (Termux) and /sbin/devin (su PATH).
# Persistence: Magisk module termux_devin_path post-fs-data.sh copies this
# file to /sbin/devin at every boot (see docs/12 section 9).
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
  chown 10183:10183 "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/devin" \
    "$HOME/.config" "$HOME/.config/devin" "$HOME/.cache" "$HOME/.cache/devin" 2>/dev/null || true
fi
exec $PREFIX/libexec/devin-real "$@"
