#!/system/bin/sh
echo "===== datetime ====="; date; getprop ro.build.display.id; getprop ro.build.fingerprint
echo "===== uptime/loadavg ====="; cat /proc/uptime; cat /proc/loadavg
echo "===== meminfo ====="; cat /proc/meminfo
echo "===== dumpsys meminfo (summary) ====="; dumpsys meminfo | grep -E "Total RAM|Free RAM|Used RAM|Lost RAM|ZRAM|Total PSS|foreground|visib|percept|backup|service|home|prev|cached|native|system|persistent"
echo "===== battery ====="; dumpsys battery
echo "===== batterystats estimated ====="; dumpsys batterystats | grep -iE "estimated|screen on|discharge|capacity" | head -30
echo "===== power_supply sysfs ====="; for f in /sys/class/power_supply/*/current_now /sys/class/power_supply/*/voltage_now /sys/class/power_supply/*/capacity /sys/class/power_supply/*/status; do [ -f "$f" ] && echo "$f: $(cat $f)"; done
echo "===== df /data ====="; df -h /data
echo "===== zram ====="; cat /proc/swaps; for z in /sys/block/zram*/mm_stat; do [ -f "$z" ] && echo "$z: $(cat $z)"; done
echo "===== process count ====="; ps -A | wc -l
echo "===== top15 by RSS ====="; ps -A -o RSS,NAME 2>/dev/null | sort -rn | head -15
echo "===== done ====="
