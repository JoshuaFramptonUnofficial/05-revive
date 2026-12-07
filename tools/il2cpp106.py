"""Read-only IL2CPP metadata v106 reader for the ORIGINAL 2005 build (Unity 6000.5.0f1), plus Class.Method -> VA via
CodeGenModule method-pointer arrays. Header is (offset,size,count) triples from byte 8 (same shape as v108).
Record sizes: types 72 B, methods 32 B, images 36 B. Type: name@0 ns@4 fieldStart@26 methodStart@30 methodCount@48 fieldCount@52 (u16 counts).
Method: name@0, token@20. Image (36 B records): name@0, typeStart@28, typeCount@32.
Usage: python -I tools/il2cpp106.py [Class.Method ...]   (no args: self-test); `names` writes names.tsv via export_names()."""
import struct, glob, sys, functools
G=__import__('os').environ.get('WOTW_DONOR_DIR', 'donor/War of The Worlds')
PEP=__import__('os').environ.get('WOTW_DONOR_DLL', 'donor/GameAssembly.dll')   # byte-identical copy of the build's dll
meta=open(glob.glob(G+'/*/il2cpp_data/Metadata/global-metadata.dat')[0],'rb').read()
pe=open(glob.glob(G+'/GameAssembly.dll')[0] if glob.glob(G+'/GameAssembly.dll') else PEP,'rb').read()
u=lambda b,o:struct.unpack_from('<I',b,o)[0]; q=lambda b,o:struct.unpack_from('<Q',b,o)[0]; h=lambda b,o:struct.unpack_from('<H',b,o)[0]
assert u(meta,0)==0xFAB11BAF and u(meta,4)==106
hdr=[(u(meta,i),u(meta,i+4),u(meta,i+8)) for i in range(8,8+12*33,12)]
key=meta.find(b'\0TripodPlayerController\0')
SP=next(o for o,s,c in hdr if o<=key<o+s)
def name(i): p=SP+i; return meta[p:meta.index(b'\0',p)].decode('utf8','replace')
TYPES,_,NT=next(x for x in hdr if x[1]==72*x[2] and x[2]>10000)
METHODS,_,NM=next(x for x in hdr if x[1]==32*x[2] and x[2]>100000)
IMAGES,_,NI=next(x for x in hdr if x[1]==36*x[2] and 50<x[2]<2000)
types=[]
for i in range(NT):
    p=TYPES+i*72
    types.append(dict(i=i,name=name(u(meta,p)),ns=name(u(meta,p+4)),ms=u(meta,p+30),mc=h(meta,p+48),fs=u(meta,p+26),fc=h(meta,p+52)))
img_of={}; imgs=[]
for k in range(NI):
    p=IMAGES+k*36; st=u(meta,p+28); cnt=u(meta,p+32); imgs.append((name(u(meta,p)),st,cnt))
    if st+cnt>NT: print('bad image',k,imgs[-1],file=sys.stderr); cnt=0 if st>=NT else NT-st
    assert cnt>=0
    for i in range(st,st+cnt): img_of[i]=imgs[-1][0]
nt=u(pe,60); opt=nt+24; base=q(pe,opt+24); sections=[]
for i in range(h(pe,nt+6)):
    p=opt+h(pe,nt+20)+40*i; sections.append((pe[p:p+8].rstrip(b'\0').decode(),*struct.unpack_from('<IIII',pe,p+8)))
def off(v):
    r=v-base
    for _,vs,rv,sz,raw in sections:
        if rv<=r<rv+max(sz,vs) and r-rv<sz: return raw+r-rv
    raise ValueError(hex(v))
def va(o):
    for _,vs,rv,sz,raw in sections:
        if raw<=o<raw+sz: return base+rv+o-raw
    raise ValueError(o)
@functools.lru_cache(None)
def module(n):
    p=pe.find(n.encode()+b'\0'); pat=struct.pack('<Q',va(p)); st=0
    while True:
        r=pe.find(pat,st)
        if r<0: return None
        st=r+1; cnt=u(pe,r+8); ptr=q(pe,r+16)
        if 1<cnt<400000:
            try:
                arr=struct.unpack_from('<'+'Q'*cnt,pe,off(ptr))
                if sum(base<=a<base+0x20000000 for a in arr[:200])>20: return arr
            except Exception: pass
def methods_of(tname, ns=None):
    out=[]
    for t in types:
        if t['name']!=tname or (ns is not None and t['ns']!=ns) or t['ms']==0xffffffff: continue
        arr=module(img_of.get(t['i'],''))
        for idx in range(t['ms'],t['ms']+t['mc']):
            p=METHODS+idx*32; row=u(meta,p+20)&0xffffff
            a=arr[row-1] if arr and row and row<=len(arr) else 0
            out.append((name(u(meta,p)),a,img_of.get(t['i'])))
    return out
def export_names(path):
    n=0
    with open(path,'w',encoding='utf-8') as f:
        for t in types:
            if t['ms']==0xffffffff or not t['mc']: continue
            arr=module(img_of.get(t['i'],'')); 
            if not arr: continue
            for idx in range(t['ms'],t['ms']+t['mc']):
                p=METHODS+idx*32; row=u(meta,p+20)&0xffffff
                if row and row<=len(arr) and arr[row-1]:
                    f.write('%x\t%s%s.%s\n'%(arr[row-1],t['ns']+'.' if t['ns'] else '',t['name'],name(u(meta,p)))); n+=1
    return n
if __name__=='__main__':
    print('types',NT,'methods',NM,'images',NI,'base',hex(base))
    for a in sys.argv[1:] or ['LightningTimer','TripodAlienCrawlRig','CageLogic']:
        for m_ in methods_of(a): print(a,m_[0],hex(m_[1]),m_[2])

# ---- field names and offsets (used by tools/inspect/post05.py) ----
@functools.lru_cache(None)
def field_table():
    probe=next(t for t in types if t['name']=='LightningTimer')
    for o,s_,c in hdr:
        if c and s_==12*c:
            try:
                if any(name(u(meta,o+i*12)) in ('timetostartlightning','StartStorm') for i in range(probe['fs'],probe['fs']+probe['fc'])): return o
            except Exception: pass
    raise RuntimeError('field table not found')
@functools.lru_cache(None)
def field_offsets():
    """{type name: {offset: field name}} from Il2CppMetadataRegistration.fieldOffsets."""
    FI=field_table(); pat=struct.pack('<Q',NT); st=0; fo=None
    while True:
        r=pe.find(pat,st)
        if r<0: break
        st=r+1
        if q(pe,r+16)==NT:
            try: fo=q(pe,r+8); off(fo); break
            except Exception: fo=None
    out={}
    for t in types:
        if t['fs']==0xffffffff or not t['fc'] or not fo: continue
        try:
            ptr=q(pe,off(fo)+8*t['i'])
            if not ptr: continue
            offs=struct.unpack_from('<%di'%t['fc'],pe,off(ptr))
            for k in range(t['fc']): out.setdefault(t['name'],{})[offs[k]]=name(u(meta,FI+(t['fs']+k)*12))
        except Exception: pass
    return out
