#!/system/bin/sh
logcat -c
(sleep 6; printf 'AT\r\n'; sleep 3; printf 'ATE0\r\n'; sleep 3) | toybox nc -U /dev/socket/rild-atci > /data/local/tmp/atci_resp.bin 2>/data/local/tmp/atci_err.txt &
NCPID=$!
sleep 4
logcat -d > /data/local/tmp/atci_log.txt
wait $NCPID 2>/dev/null
logcat -d >> /data/local/tmp/atci_log.txt
echo "=== err ==="; cat /data/local/tmp/atci_err.txt
echo "=== resp ==="; od -c /data/local/tmp/atci_resp.bin | head -20
