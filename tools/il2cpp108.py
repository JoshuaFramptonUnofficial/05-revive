"""Read-only IL2CPP metadata v108 reader for this game (sections located by record size + validation),
plus native method address mapping via CodeGenModule method-pointer arrays. Adapted from the archived inspect_loader/map_native."""
import struct, re, sys, json, functools
G=__import__('os').environ.get('WOTW_GAME_DIR', 'game')
def steam_build():
    """Steam buildid of the installed game (appmanifest), for labelling reports; 'unknown' if unreadable."""
    try:
        acf=open(__import__('os').environ.get('WOTW_APPMANIFEST', 'appmanifest_5266200.acf'),encoding='utf-8',errors='replace').read()
        return re.search(r'"buildid"\s+"(\d+)"', acf).group(1)
    except Exception:
        return 'unknown'
meta=open(G+'/War of the Worlds_Data/il2cpp_data/Metadata/global-metadata.dat','rb').read()
pe=open(G+'/GameAssembly.dll','rb').read()
u=lambda b,o:struct.unpack_from('<I',b,o)[0]; q=lambda b,o:struct.unpack_from('<Q',b,o)[0]; h=lambda b,o:struct.unpack_from('<H',b,o)[0]
assert u(meta,0)==0xFAB11BAF and u(meta,4)==108
hdr=[(i,u(meta,i),u(meta,i+4),u(meta,i+8)) for i in range(8,500,12)]
key=meta.find(b'\0TripodPlayerController\0')
SP=next(o for _,o,s,c in hdr if o<=key<o+s)
def name(i): p=SP+i; return meta[p:meta.index(b'\0',p)].decode('utf8','replace')
def secs(rec): return [(o,s,c) for _,o,s,c in hdr if c and s==rec*c]
def valid_names(o,c,rec,off=0,n=50):
    try: return sum(1 for k in range(min(n,c)) if re.fullmatch(r'[\w<>`.$|\[\]=,-]+',name(u(meta,o+k*rec+off)) or '')) > n*0.8
    except Exception: return False
TYPES=next(o for o,s,c in secs(72) if valid_names(o,c,72))
NT=next(c for o,s,c in secs(72) if o==TYPES)
METHODS=next(o for o,s,c in secs(32) if valid_names(o,c,32))
IMAGES=next(o for o,s,c in secs(54) if valid_names(o,c,54,0,5))
NI=next(c for o,s,c in secs(54) if o==IMAGES)
types=[]
for i in range(NT):
    p=TYPES+i*72
    types.append(dict(i=i,name=name(u(meta,p)),ns=name(u(meta,p+4)),fs=u(meta,p+26),ms=u(meta,p+30),mc=h(meta,p+48),fc=h(meta,p+52)))
# FieldDefinition table (12-byte records: nameIndex, typeIndex, token). Auto-detected per game build (it was hard-coded
# as 29594196 for build 26773269 and broke when the game updated): pick the 12-byte table where a known field resolves.
def _field_table():
    probe=next(t for t in types if t['name']=='TripodPlayerController')
    for o,s_,c in secs(12):
        try:
            names=[name(u(meta,o+i*12)) for i in range(probe['fs'],probe['fs']+probe['fc'])]
        except Exception: continue
        if 'UberLights' in names: return o
    raise RuntimeError('field table not found: TripodPlayerController.UberLights did not resolve')
FIELDS=_field_table()
img_of={}
for k in range(NI):
    p=IMAGES+k*54; st=h(meta,p+8); cnt=u(meta,p+10)
    for i in range(st,st+cnt): img_of[i]=name(u(meta,p))
nt=u(pe,60); opt=nt+24; base=q(pe,opt+24); sections=[]
for i in range(h(pe,nt+6)):
    p=opt+h(pe,nt+20)+40*i; sections.append((pe[p:p+8].rstrip(b'\0').decode(),*struct.unpack_from('<IIII',pe,p+8)))
def off(va):
    r=va-base
    for _,vs,rv,sz,raw in sections:
        if rv<=r<rv+max(sz,vs) and r-rv<sz: return raw+r-rv
    raise ValueError(hex(va))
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
            p=METHODS+idx*32; tok=u(meta,p+20); row=tok&0xffffff
            a=arr[row-1] if arr and row and row<=len(arr) else 0
            out.append((name(u(meta,p)),a,img_of.get(t['i'])))
    return out
def fields_of(tname):
    for t in types:
        if t['name']==tname and t['fs']!=0xffffffff:
            return [name(u(meta,FIELDS+i*12)) for i in range(t['fs'],t['fs']+t['fc'])]
if __name__=='__main__':
    print('sections: strings',SP,'types',TYPES,NT,'methods',METHODS,'fields',FIELDS,'images',IMAGES,NI)
    for tn in sys.argv[1:]:
        ms=methods_of(tn); print(f'== {tn}: {len(ms)} methods, image {ms[0][2] if ms else None}')
        for n,a,_ in ms:
            if re.search(r'Uber|Beam|Spotlight|Pilot|Lamp|Exposure|intens|Intens|Lighting',n): print(f'   {a:#x} {n}')
