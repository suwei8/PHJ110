#!/system/bin/sh
SOCK=/dev/socket/adb_atci_socket
FIFO=/data/local/tmp/atci_fifo2
OUT=/data/local/tmp/atci_q.log
rm -f $FIFO $OUT; mkfifo $FIFO
toybox nc -U $SOCK < $FIFO > $OUT 2>&1 &
NC=$!
exec 9>$FIFO
for c in 'AT+ESIPREGINFO?' 'AT+EIMSREGURI?' 'AT+EIMSPDN?' 'AT+EAPNACT?' 'AT+ESIPCPI?' 'AT+COPS?' 'AT+EIMSCFG?' 'AT+CREG?' 'AT+CEREG?' 'AT+C5GREG?'; do
  printf '%s\r\n' "$c" >&9; sleep 1
done
exec 9>&-
wait $NC 2>/dev/null
cat $OUT
