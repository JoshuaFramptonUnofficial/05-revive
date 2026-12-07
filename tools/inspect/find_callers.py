"""All direct call/jmp sites targeting given VAs in the current GameAssembly.dll (scans raw bytes per PE section, not
per-function). Usage: find_callers.py 0xVA [0xVA ...]   (run from project root with tools/venv python -I)
FIXED 3 Dec 2026 (round 3, P6-A2): the old version used ONE global raw-offset->VA delta for the whole file, which
returns 0 hits whenever a section's raw size differs from its virtual size (the `il2cpp` section on build 27104697
has such a gap, maybe others on other builds). Map per PE section instead (il2cpp108.sections already has this)."""
import sys, re, struct, bisect
sys.path.insert(0,'tools')
import dis108 as d, il2cpp108 as il
pe=d.pe; base=il.base
targets={int(t,16) for t in sys.argv[1:]}
names=sorted(d.addr_name)
hits={t:[] for t in targets}
for s in il.sections:
    name,vs,rva,rsz,raw=s
    mv=bytes(pe[raw:raw+rsz])
    for m in re.finditer(rb'[\xe8\xe9]',mv):
        o=m.start()
        if o+5>len(mv): break
        rel=struct.unpack_from('<i',mv,o+1)[0]
        tv=base+rva+o+5+rel
        if tv in targets: hits[tv].append(base+rva+o)
for t,v in hits.items():
    print(hex(t),len(v))
    for va in v[:40]:
        i=bisect.bisect_right(names,va)-1
        print('   ',hex(va),'in',d.addr_name[names[i]],hex(names[i]))
