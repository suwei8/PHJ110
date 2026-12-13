#!/system/bin/sh
# interactive ATCI session over adb_atci_socket; logs everything to /data/local/tmp/atci_session.log
SOCK=/dev/socket/adb_atci_socket
FIFO=/data/local/tmp/atci_fifo
OUT=/data/local/tmp/atci_session.log
rm -f $FIFO $OUT; mkfifo $FIFO
# hold fifo open for writing on fd 9 so nc stays connected
toybox nc -U $SOCK < $FIFO > $OUT 2>&1 &
NC=$!
exec 9>$FIFO
at() { printf '%s\r\n' "$1" >&9; sleep "${2:-1}"; }
echo "== session start $(date) ==" >> $OUT.mark
# sanity
at AT 1
# ColorOS sequence (docs/13 2.2)
at 'AT+EIMSRCS=0,0' 2
at 'AT+EIMSCFG=1,0,0,0,1,1' 2
at 'AT+EIMSCFG=3,0,0,0,1,1' 2
at 'AT+EIMSCFG=3,1,0,0,1,1' 2
at 'AT+EIMSCFG=3,3,0,0,1,1' 5
# query IMS reg state
at 'AT+CIREG?' 1
at 'AT+EAPNACT?' 1
exec 9>&-
wait $NC 2>/dev/null
echo "=====LOG====="; cat $OUT
