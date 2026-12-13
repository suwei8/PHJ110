import re
for name in ["volte_rcs_ua","rcs_volte_stack"]:
    d=open("raw/diag/vendorims/vims/"+name,"rb").read()
    strs=[s.decode("latin1") for s in re.findall(rb"[\x20-\x7e]{4,}", d)]
    print("#"*20,name)
    seen=set()
    for s in strs:
        if s in seen: continue
        seen.add(s)
        if re.search(r"config|Config|persist\.|/vendor|/data|\.xml|\.conf|\.dat|slot|Slot|argv|argc|Usage|usage|Incorrect|uid|system", s) and len(s)<120:
            print(s)
