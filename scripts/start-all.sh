#!/data/data/com.termux/files/usr/bin/sh
# start-all.sh — Termux:Boot 统一拉起（2026-12-14 扩展）
# 链：~/.termux/boot/10-sshd.sh -> termux-wake-lock -> start-all.sh -> exec sshd -D
export HOME=/data/data/com.termux/files/home
export PATH=/data/data/com.termux/files/usr/bin:$PATH

# adbd 开 tcp:5555（重启不持久，每次开机重设；frp phj110-sj-adb 依赖它）
su -c 'setprop service.adb.tcp.port 5555; stop adbd; start adbd' 2>/dev/null

pgrep -x sshd >/dev/null || sshd
pgrep -x cloudflared >/dev/null || nohup sh $HOME/start-tunnel.sh > $HOME/cloudflared.log 2>&1 &
pgrep -x frpc >/dev/null || nohup frpc -c $HOME/frpc-cn.toml > $HOME/frpc.log 2>&1 &
pgrep -f 'phone-api/server.py' >/dev/null || nohup python $HOME/phone-api/server.py > $HOME/phone-api/api.log 2>&1 &

sleep 1; pgrep -x sshd; pgrep -x cloudflared; pgrep -x frpc; pgrep -f 'phone-api/server.py'
