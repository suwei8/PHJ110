import re,zipfile,os
base="raw/diag/stims/stims"
for p in sorted(os.listdir(base)):
    fp=base+"/"+p
    if p.endswith(".jar"):
        z=zipfile.ZipFile(fp)
        names=[n for n in z.namelist() if n.endswith(".class")]
        print("#"*10,p,"classes",len(names))
        print("\n".join(names[:50]))
    elif p.endswith(".so"):
        d=open(fp,"rb").read()
        print("#"*10,p,"ELF",{1:"32",2:"64"}[d[4]],len(d))
        strs=[s.decode("latin1") for s in re.findall(rb"[\x20-\x7e]{5,}",d)]
        keys=[s for s in dict.fromkeys(strs) if re.search(r"Java_com_mediatek|JNI|jni|imsma|Imsa|socket|Socket|/dev/|vendor\.|mediatek\.|\.so$|Service|service",s)]
        print("\n".join(keys[:100]))
    else:
        print("#"*10,p); print(open(fp).read())
