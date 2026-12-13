#!/system/bin/sh
content update --uri content://telephony/carriers --bind type:s:ims,ia --where "_id=2823"
content query --uri content://telephony/carriers --projection _id,name,apn,type,numeric --where "_id=2823"
