"""Direct call/jmp sites to given VAs in the ORIGINAL 05 GameAssembly.dll, named via il2cpp106 (~100 s load). Usage: find_callers05.py 0xVA ..."""
import sys,re,struct,bisect
sys.path.insert(0,'tools'); import il2cpp106 as L
pe=L.pe; T={int(t,16) for t in sys.argv[1:]}
nm={}
for l in open('analysis/data/05-code/names.tsv',encoding='utf-8'):
    a,n=l.rstrip('\n').split('\t'); nm[int(a,16)]=n
ks=sorted(nm); d=L.va(0x1000)-0x1000
for m in re.finditer(rb'[\xe8\xe9]',pe):
    o=m.start()
    if o+5>len(pe): continue
    rel=struct.unpack_from('<i',pe,o+1)[0]; tgt=o+d+5+rel
    if tgt in T:
        v=o+d; i=bisect.bisect_right(ks,v)-1
        print(hex(tgt),'<-',hex(v),nm[ks[i]] if i>=0 else '?')
