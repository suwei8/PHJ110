#!/system/bin/sh
# late_start service: keep EAIC=2 (incoming IMS call indication) forever.
# rild sends AT+EAIC=3 at every radio init; this loop re-asserts =2.
SOCK=/dev/socket/adb_atci_socket
LOG=/data/local/tmp/eaic_svc.log
echo "started $(date)" > "$LOG"
for i in $(seq 1 120); do [ -S "$SOCK" ] && break; sleep 1; done
echo "socket ready $(date)" >> "$LOG"
while true; do
  F=/data/local/tmp/eaic_w_fifo
  O=/data/local/tmp/eaic_w_out
  rm -f "$F" "$O"; mkfifo "$F"
  timeout 10 sh -c 'toybox nc -U /dev/socket/adb_atci_socket < /data/local/tmp/eaic_w_fifo > /data/local/tmp/eaic_w_out 2>&1 & exec 9>/data/local/tmp/eaic_w_fifo; printf "AT+EAIC=2\r\n" >&9; sleep 1; exec 9>&-' 
  echo "$(date): $(cat $O 2>/dev/null | tr -d '\r')" >> "$LOG"
  sleep 15
done
