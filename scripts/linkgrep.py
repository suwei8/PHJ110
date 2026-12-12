import re, sys

path = sys.argv[1]
pats = sys.argv[2:]
h = open(path, encoding='utf-8', errors='replace').read()
links = re.findall(r'href="([^"]+)"', h)
print('total links', len(links))
for p in pats:
    hits = [l for l in links if p.lower() in l.lower()]
    print(f'--- pattern {p!r}: {len(hits)} hits ---')
    for l in hits[:30]:
        print(l)
print('--- first 25 links ---')
for l in links[:25]:
    print(l)
