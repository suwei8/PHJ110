#!/system/bin/sh
content query --uri content://telephony/carriers --projection _id,name,apn,type,protocol,numeric,carrier_enabled --where "_id>=2816 AND _id<=2830"
