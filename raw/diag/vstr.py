import re,glob,os
def elfclass(p):
    with open(p,"rb") as f: h=f.read(20)
    if h[:4]!=b"\x7fELF": return "not-elf"
    return {1:"ELF32",2:"ELF64"}[h[4]]
for p in sorted(glob.glob("raw/diag/vendorims/vims/*")):
    data=open(p,"rb").read()
    print("="*20, os.path.basename(p), elfclass(p), len(data))
    strs=re.findall(rb"[\x20-\x7e]{4,}", data)
    s=b"\n".join(strs).decode("latin1")
    for kw in ["rcsua","clientapi","volte_core","librcs","hidl","oplus","persist.","ro.vendor","socket","SIP/","REGISTER","libvolte"]:
        hits=[x for x in s.splitlines() if kw.lower() in x.lower()]
        uniq=[]
        for x in hits:
            if x not in uniq: uniq.append(x)
        if uniq:
            print("--",kw)
            for x in uniq[:25]: print("   ",x[:140])
