#!/data/data/com.termux/files/usr/bin/sh
# 在 Termux 内执行：pkg install openssh termux-services；生成 host key；写 boot 自启
set -e
export HOME=/data/data/com.termux/files/home
export PREFIX=/data/data/com.termux/files/usr
export TMPDIR=/data/data/com.termux/files/usr/tmp
export PATH=$PREFIX/bin:$PREFIX/bin/applets:$PATH
mkdir -p "$HOME" "$TMPDIR"
echo "== pkg update / install =="
pkg update -y || true
pkg install -y openssh termux-services
echo "== sshd host keys =="
[ -f "$PREFIX/etc/ssh/ssh_host_ed25519_key" ] || ssh-keygen -t ed25519 -f "$PREFIX/etc/ssh/ssh_host_ed25519_key" -N ""
[ -f "$PREFIX/etc/ssh/ssh_host_rsa_key" ] || ssh-keygen -t rsa -b 4096 -f "$PREFIX/etc/ssh/ssh_host_rsa_key" -N ""
echo "== sshd_config (port 8022, pubkey+password) =="
grep -q "^Port 8022" "$PREFIX/etc/ssh/sshd_config" || echo "Port 8022" >> "$PREFIX/etc/ssh/sshd_config"
grep -q "^PasswordAuthentication yes" "$PREFIX/etc/ssh/sshd_config" || echo "PasswordAuthentication yes" >> "$PREFIX/etc/ssh/sshd_config"
echo "== boot autostart =="
mkdir -p ~/.termux/boot
cat > ~/.termux/boot/sshd <<'EOS'
#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock
sshd
EOS
chmod +x ~/.termux/boot/sshd
echo "== start sshd now =="
termux-wake-lock || true
sshd || sv-enable sshd || true
echo "SETUP_DONE"
sshd -T 2>/dev/null | grep -E '^(port|passwordauthentication|pubkeyauthentication) ' || true
netstat -tlnp 2>/dev/null | grep 8022 || ss -tlnp 2>/dev/null | grep 8022 || echo "(netstat unavailable)"
