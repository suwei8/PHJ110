#!/system/bin/sh
# OpenCode launcher for Termux (normal app-uid and Magisk su environments).
# Magisk su resets PATH (Termux bin removed) and HOME=/ , so fix env here,
# then delegate to the guysoft Termux wrapper (keeps the libtagfix
# LD_PRELOAD that disables Bionic heap pointer tagging).
# Installed to: $PREFIX/bin/opencode and /sbin/opencode (su PATH).
# Persistence: Magisk module termux_devin_path post-fs-data.sh copies this
# file to /sbin/opencode at every boot (see docs/12 section 10).
case "${HOME:-}" in
  ""|"/"|"/root") HOME=/data/data/com.termux/files/home ;;
esac
export HOME
export PREFIX=/data/data/com.termux/files/usr
export TMPDIR=$PREFIX/tmp
export OPENCODE_TMPDIR=$PREFIX/tmp
export PATH=$PREFIX/bin:$PREFIX/bin/applets:$PATH
export LD_LIBRARY_PATH=$PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
mkdir -p "$TMPDIR" "$HOME/.local/share/opencode" "$HOME/.config/opencode" "$HOME/.cache/opencode" 2>/dev/null || true
if [ "$(id -u)" = "0" ]; then
  chown 10183:10183 "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/opencode" \
    "$HOME/.config" "$HOME/.config/opencode" "$HOME/.cache" "$HOME/.cache/opencode" 2>/dev/null || true
fi
exec $PREFIX/bin/opencode-guysoft "$@"
