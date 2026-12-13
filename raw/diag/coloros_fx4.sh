#!/system/bin/sh
echo "== early boot 00:04:40-00:05:10 (ims related, any pid) =="
logcat -b all -d -v time | grep -E '01-01 00:0(4:4[0-9]|4:5[0-9]|5:0[0-9])' | grep -iE 'ims|eims|esip|pdn|cireg' | head -150
echo "== early boot pid 5502 (phone) =="
logcat -b all -d -v time | grep -E '01-01 00:04:(4[0-9]|5[0-9])' | grep -E '\( *5502\)' | head -60
echo "== early boot pid 7023 (mediatek.ims) =="
logcat -b all -d -v time | grep -E '01-01 00:04:(4[0-9]|5[0-9])' | grep -E '\( *7023\)' | head -60
echo "== EIMSPDN / REGURI lines =="
logcat -b all -d -v time | grep -E 'EIMSPDN|EIMSREGURI|ESIPREGINFO' | head -40
echo "== phone-side ims tags =="
logcat -b all -d -v time | grep -iE 'MtkIms|ImsManager|ImsRIL|RmcIms|ImsService' | grep -E '\( *5502\)' | head -60
echo "== done =="
