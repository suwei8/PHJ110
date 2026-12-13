import re,os
for name in ["volte_rcs_ua","rcs_volte_stack","volte_clientapi_ua"]:
    p="raw/diag/vendorims/vims/"+name
    data=open(p,"rb").read()
    strs=[s.decode("latin1") for s in re.findall(rb"[\x20-\x7e]{4,}", data)]
    print("#"*30, name)
    pats=re.compile(r"\.so$|service|Service|socket|Socket|rcs|RCS|volte|VoLTE|IMS|Ims|ims|register|Register|channel|Channel|clientapi|Clientapi|ClientAPI|UA|ua_|volte_core", re.I)
    seen=set(); out=[]
    for s in strs:
        if s in seen: continue
        seen.add(s)
        if pats.search(s) and len(s)<130: out.append(s)
    print("\n".join(out[:220]))
