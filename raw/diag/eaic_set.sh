#!/system/bin/sh
SOCK=/dev/socket/adb_atci_socket
FIFO=/data/local/tmp/e2_fifo
OUT=/data/local/tmp/e2_out.log
rm -f $FIFO $OUT; mkfifo $FIFO
toybox nc -U $SOCK < $FIFO > $OUT 2>&1 &
NC=$!
exec 9>$FIFO
printf 'AT+EAIC=2\r\n' >&9; sleep 1.5
printf 'AT+EAIC?\r\n' >&9; sleep 1.5
exec 9>&-
wait $NC 2>/dev/null
cat $OUT
