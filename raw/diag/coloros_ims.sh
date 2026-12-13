#!/system/bin/sh
echo "== fingerprint"
getprop ro.build.fingerprint; getprop ro.build.version.release; getprop ro.build.type
echo "== ims-ish processes"
ps -A | grep -iE 'ims|rcs|volte|clientapi|telephony|radio'
echo "== lshal ims/rcs/clientapi"
lshal 2>/dev/null | grep -iE 'imsa|rcs|clientapi|mediatek\.hardware|oplus\.hardware\.ims|IRadioOp|OpIms'
echo "== service list ims"
service list | grep -iE 'ims|rcs|volte'
echo "== props"
getprop | grep -iE 'ims|volte|rcs|clientapi|optr|operator|vonr'
echo "== telephony.registry ims"
dumpsys telephony.registry 2>/dev/null | grep -iE 'mIms|imsReg|ImsRegistration|availableServices' | head -20
echo "== isms"
dumpsys isms 2>/dev/null | head -50
echo "== vendor bins"
ls /vendor/bin | grep -iE 'ims|rcs|volte'
ls /vendor/bin/hw 2>/dev/null | grep -iE 'ims|rcs|radio|oplus'
echo "== odm"
ls /odm/lib64 2>/dev/null | grep -iE 'ims|oplus'
ls /odm/bin/hw 2>/dev/null
echo "== system priv-app"
ls /system/priv-app | grep -iE 'ims|rcs|phone|tele'
echo "== root"
su -c id 2>&1
echo "== logcat ims sip"
logcat -d -b all -v brief 2>/dev/null | grep -iE 'REGISTER|P-CSCF|pcscf|Imsa|IMSA|imsa|rcsua|clientapi|SIP' | tail -40
