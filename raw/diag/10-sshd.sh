#!/data/data/com.termux/files/usr/bin/sh
termux-wake-lock
sh /data/data/com.termux/files/home/start-all.sh
exec sshd -D
