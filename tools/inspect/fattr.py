"""fields of a class in declaration order with attrs/type/offset. fattr.py Class [onlyNew modnames.txt]"""
import sys,struct; sys.path.insert(0,'tools')
from il2cpp108 import *
import il2cpp108 as il
NTv=NT
pat=struct.pack('<Q',NTv); st=0; R=None
while True:
    r=pe.find(pat,st)
    if r<0: break
    st=r+1
    if q(pe,r+16)==NTv:
        try: off(q(pe,r+8)); R=r; break
        except Exception: pass
tcount=q(pe,R-16); tptr=q(pe,R-8); fo=q(pe,R+8)
TYPEN={1:'void',2:'bool',3:'char',4:'i1',5:'u1',6:'i2',7:'u2',8:'int',9:'uint',0xa:'long',0xb:'ulong',0xc:'float',0xd:'double',0xe:'string',0x11:'valuetype',0x12:'class',0x14:'array',0x15:'genericinst',0x1d:'szarray',0x13:'var'}
def fields(tn):
    t=[x for x in types if x['name']==tn][0]
    ptr=q(pe,off(fo)+8*t['i']); offs=struct.unpack_from('<%di'%t['fc'],pe,off(ptr))
    out=[]
    for k in range(t['fc']):
        p=FIELDS+(t['fs']+k)*12; nm=name(u(meta,p)); ti=u(meta,p+4)
        tp=q(pe,off(tptr)+8*ti); bits=u(pe,off(tp)+8); attrs=bits&0xffff; ty=(bits>>16)&0xff
        out.append((nm,offs[k],attrs,TYPEN.get(ty,hex(ty))))
    return out
if __name__=='__main__':
    tn=sys.argv[1]; mod=set(open(sys.argv[2]).read().split()) if len(sys.argv)>2 else None
    for nm,o,a,ty in fields(tn):
        static=a&0x10; pub=(a&7)==6; nonser=a&0x80; lit=a&0x40
        tag=('S' if static else 'i')+('P' if pub else '-')+('N' if nonser else '-')+('L' if lit else '-')
        new = mod is not None and nm not in mod
        print(('NEW ' if new else '    '),tag,hex(o),ty,nm)
