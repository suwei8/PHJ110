#!/system/bin/sh
# OpenCode launcher for Termux (normal app-uid and Magisk su environments).
# Magisk su resets PATH (Termux bin removed) and HOME=/ , so fix env here,
# then delegate to the guysoft Termux wrapper (keeps the libtagfix
# LD_PRELOAD that disables Bionic heap pointer tagging).
# Installed to: $PREFIX/bin/opencode, /sbin/opencode (su PATH, tmpfs),
# and /mnt/scratch/overlay/system/upper/product/bin/opencode which appears
# at /product/bin/opencode (su PATH) after every boot via the persistent
# scratch overlay — Magisk module persistence is unreliable on this device
# (see docs/12 section 13).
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
  TUID=$(stat -c %u /data/data/com.termux 2>/dev/null || echo 10185)
  chown $TUID:$TUID "$HOME/.local" "$HOME/.local/share" "$HOME/.local/share/opencode" \
    "$HOME/.config" "$HOME/.config/opencode" "$HOME/.cache" "$HOME/.cache/opencode" 2>/dev/null || true
fi
exec $PREFIX/bin/opencode-guysoft "$@"
