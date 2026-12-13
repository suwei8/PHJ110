#!/system/bin/sh
SOCK=/dev/socket/adb_atci_socket
FIFO=/data/local/tmp/eaic_fifo
OUT=/data/local/tmp/eaic_out.log
rm -f $FIFO $OUT; mkfifo $FIFO
toybox nc -U $SOCK < $FIFO > $OUT 2>&1 &
NC=$!
exec 9>$FIFO
for c in 'AT+EIMSCALLMODE?' 'AT+EIMSCALLMODE=?' 'AT+EAIC?' 'AT+CLCC'; do
  printf '%s\r\n' "$c" >&9; sleep 1.5
done
exec 9>&-
wait $NC 2>/dev/null
cat $OUT
