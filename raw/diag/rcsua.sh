#!/system/bin/sh
echo "== bins containing rcsua service"
grep -a -l 'rcsua.service.IRcsUaService' /vendor/bin/* /vendor/bin/hw/* /odm/bin/* /odm/bin/hw/* /system/bin/* /system_ext/bin/* 2>/dev/null
echo "== bins containing plain rcsua"
for f in /vendor/bin/* /vendor/bin/hw/* /odm/bin/hw/*; do
  [ -f "$f" ] || continue
  n=$(grep -a -c 'rcsua' "$f" 2>/dev/null)
  [ "$n" = "0" ] || echo "$f $n"
done
echo "== libs containing rcsua"
for f in /vendor/lib/*.so /vendor/lib64/*.so /odm/lib*/**.so; do
  [ -f "$f" ] || continue
  n=$(grep -a -c 'rcsua' "$f" 2>/dev/null)
  if [ "$n" != "0" ] && [ -n "$n" ]; then echo "$f $n"; fi
done
echo "== proc of volte_rcs_ua"
pid=$(pidof volte_rcs_ua)
echo "pid=$pid"
if [ -n "$pid" ]; then
  cat /proc/$pid/status | head -6
  ls -l /proc/$pid/fd 2>/dev/null | head -20
  cat /proc/$pid/wchan; echo
  echo "-- cmdline"; tr '\0' ' ' < /proc/$pid/cmdline; echo
fi
echo "== sockets"
ls -l /dev/socket | grep -iE 'rcs|volte|ims|clientapi'
echo "== service list rcs"
service list | grep -iE 'rcs|volte|imsa|clientapi'
