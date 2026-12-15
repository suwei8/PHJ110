#!/data/data/com.termux/files/usr/bin/sh
# start-all.sh — Termux:Boot 统一拉起 + 守护巡检（2026-12-15 修复 force-stop 团灭 + pgrep 盲区）
# 坑1：Termux 被 am force-stop / 划卡杀掉时，应用进程组内所有子进程陪葬
#     → 所有守护必须 setsid 脱离进程组；boot 脚本自身也不能 exec 前台服务
# 坑2：Magisk su 降权上下文（u:r:magisk:s0）里 pgrep 看不到 untrusted_app 域进程
#     → 巡检/查重必须在 root 上下文跑，服务再以 u0_a185+inet 组拉起（DNS 需要 inet）
# 坑3：su -G 会把主组也改掉（egid=3003），sshd 给 devpts 从节点 chown 撞 EPERM →
#     交互 SSH 被断；必须 -g 10185 -G 3003 保住主组
export HOME=/data/data/com.termux/files/home
export PATH=/data/data/com.termux/files/usr/bin:$PATH
TPRE=/data/data/com.termux/files/usr/bin

# 统一到 root 上下文（pgrep 全可见）
if [ "$(id -u)" != "0" ]; then
  exec su -c "sh $HOME/start-all.sh $1"
fi

# adbd 开 tcp:5555（重启不持久，每次开机重设；frp phj110-sj-adb 依赖它）
setprop service.adb.tcp.port 5555; stop adbd; start adbd 2>/dev/null

pgrep -x sshd >/dev/null || su -g 10185 -G 3003 10185 -c "setsid $TPRE/sshd"
pgrep -x cloudflared >/dev/null || su -g 10185 -G 3003 10185 -c "setsid nohup sh $HOME/start-tunnel.sh > $HOME/cloudflared.log 2>&1 &"
pgrep -x frpc >/dev/null || su -g 10185 -G 3003 10185 -c "setsid nohup frpc -c $HOME/frpc-cn.toml > $HOME/frpc.log 2>&1 &"
pgrep -f 'phone-api/server[.]py' >/dev/null || su -g 10185 -G 3003 10185 -c "export HOME=$HOME PATH=$TPRE:\$PATH; setsid nohup $TPRE/python3 $HOME/phone-api/server.py > $HOME/phone-api/api.log 2>&1 &"
pgrep -f 'sms2mail[.]py' >/dev/null || su -g 10185 -G 3003 10185 -c "export HOME=$HOME PATH=$TPRE:\$PATH; setsid nohup $TPRE/python3 $HOME/sms2mail.py > $HOME/sms2mail.log 2>&1 &"

# 守护巡检：每 120s 自查一遍，任何服务掉了都重新拉起（含 sshd 意外死亡场景）
# watchdog 必须保持 root 上下文，否则 pgrep 看不到服务进程导致重复拉起
# 注意：模式必须写成 x[.]y 防自匹配（pgrep 调用方的 cmdline 里含字面量）
if [ "$1" != "--inner" ]; then
  pgrep -f 'watchdog[.]sh' >/dev/null || setsid nohup sh $HOME/watchdog.sh >/dev/null 2>&1 &
fi

sleep 1; pgrep -x sshd; pgrep -x cloudflared; pgrep -x frpc; pgrep -f 'phone-api/server.py'; pgrep -f 'sms2mail.py'
