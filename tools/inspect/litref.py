"""find code referencing string literal indexes: litref.py IDX [IDX...]"""
import sys,os,struct,re; sys.path.insert(0,'tools'); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from il2cpp108 import pe,sections,base,va
import dis108 as d, bisect
names=sorted(d.addr_name)
def owner(a):
    i=bisect.bisect_right(names,a)-1
    return d.addr_name[names[i]] if i>=0 else '?'
import os
text=[s for s in sections if s[0]==os.environ.get('SEC','il2cpp')][0]
_,tvs,trv,tsz,traw=text
want={}
for idx in map(int,sys.argv[1:]):
    enc=struct.pack('<Q',(4<<29)|(idx<<1)|1); st=0
    while True:
        r=pe.find(enc,st)
        if r<0: break
        st=r+1
        try: want[va(r)]=idx
        except Exception: pass
print('slots',{hex(k):v for k,v in want.items()})
pat=re.compile(rb'[\x48\x4c][\x8b\x8d][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]',re.S)
tb=memoryview(pe)[traw:traw+tsz].tobytes()
u=struct.unpack_from
for m in pat.finditer(tb):
    p=m.start()+3
    t=base+trv+p+4+u('<i',tb,p)[0]
    if t in want:
        a=base+trv+m.start(); print('  lit',want[t],'ref at',hex(a),owner(a))
