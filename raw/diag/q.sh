#!/system/bin/sh
content query --uri content://telephony/carriers --projection _id,name,apn,type,protocol,roaming_protocol,numeric,carrier_enabled --where "_id>=2789"
