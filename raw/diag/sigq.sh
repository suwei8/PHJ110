#!/system/bin/sh
SOCK=/dev/socket/adb_atci_socket
FIFO=/data/local/tmp/sigq_fifo
OUT=/data/local/tmp/sigq_out.log
rm -f $FIFO $OUT; mkfifo $FIFO
toybox nc -U $SOCK < $FIFO > $OUT 2>&1 &
NC=$!
exec 9>$FIFO
for c in 'AT+CESQ' 'AT+ECSQ' 'AT+COPS?' 'AT+ENWINFO' 'AT+ECELSCANG' 'AT+ERAT?' 'AT+C5GREG?' 'AT+CEREG?' 'AT+CGCONTRDP'; do
  printf '%s\r\n' "$c" >&9; sleep 1.5
done
exec 9>&-
wait $NC 2>/dev/null
cat $OUT
