#!/data/data/com.termux/files/usr/bin/sh
# watchdog.sh — 每 120s 重跑 start-all.sh（幂等），服务掉了自动拉起
export HOME=/data/data/com.termux/files/home
export PATH=/data/data/com.termux/files/usr/bin:$PATH
while :; do sleep 120; sh $HOME/start-all.sh --inner >/dev/null 2>&1; done
