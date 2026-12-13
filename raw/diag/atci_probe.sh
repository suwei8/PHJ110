#!/system/bin/sh
echo "== /dev atci =="
ls -l /dev | grep -i atci
echo "== /dev/socket =="
ls -l /dev/socket 2>/dev/null | grep -iE 'atci|ril|md'
echo "== props =="
getprop | grep -i atci
echo "== processes =="
ps -A | grep -i atci
echo "== vendor atci bits =="
ls /vendor/lib64/hw 2>/dev/null | grep -i atci
ls /vendor/lib64 2>/dev/null | grep -i atci
ls /vendor/bin/hw 2>/dev/null | grep -i atci
echo "== lshal atci =="
lshal 2>/dev/null | grep -i atci
echo "== done =="
