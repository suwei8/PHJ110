#!/data/data/com.termux/files/usr/bin/sh
export HOME=/data/data/com.termux/files/home
export PATH=/data/data/com.termux/files/usr/bin:$PATH
pgrep -x sshd >/dev/null || sshd
pgrep -x cloudflared >/dev/null || nohup sh $HOME/start-tunnel.sh > $HOME/cloudflared.log 2>&1 &
sleep 1; pgrep -x sshd; pgrep -x cloudflared
