#!/system/bin/sh
echo "== AT commands mentioning IMS/SIP/PDN (last 120)"
logcat -d -b all -v brief 2>/dev/null | grep -E 'AT[<>] ' | grep -iE 'EIMS|CIREG|CGDCONT|CGCONTRDP|ESIP|IMS|EIP|EREG|CGACT|CGEQ' | tail -120
echo "== vonr/eims props"
getprop | grep -iE 'vonr|eims|ims|volte|optr|rat'
echo "== ims registration dumpsys"
dumpsys telephony.registry 2>/dev/null | grep -iE 'mImsReg|ImsRegistration|ImsPhone' | head -20
echo "== ims service dumpsys"
dumpsys activity services com.mediatek.ims 2>/dev/null | head -30
echo "== data connection list ims"
dumpsys telephony.registry 2>/dev/null | grep -iE 'ims_0|pcscf|PCSCF' | head
echo "== radio props extra"
getprop | grep -iE 'persist.vendor.radio|persist.vendor.mtk|ro.vendor.mtk' | head -60
