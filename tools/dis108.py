"""Disassemble selected game methods with labels. Usage: dis108.py Type.Method [Type.Method ...]"""
import sys, struct, re, pickle, os
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from il2cpp108 import *
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
# The name cache is keyed to the exact game build (size + mtime of GameAssembly.dll and global-metadata.dat), so a game
# update can never reuse stale labels (it did once: analysis on 27 Nov 2026 ran on a cache from the previous build).
_st=lambda p:'%d-%d'%(os.stat(p).st_size,int(os.stat(p).st_mtime))
CACHE=os.path.join(os.path.dirname(__file__),'il2cpp108-cache-%s-%s.pkl'%(_st(G+'/GameAssembly.dll'),_st(G+'/War of the Worlds_Data/il2cpp_data/Metadata/global-metadata.dat')))
for _old in __import__('glob').glob(os.path.join(os.path.dirname(__file__),'il2cpp108-cache*.pkl')):
    if _old!=CACHE:
        try: os.remove(_old)
        except OSError: pass
if os.path.exists(CACHE): addr_name, field_off = pickle.load(open(CACHE,'rb'))
else:
    addr_name={}
    for t in types:
        if t['ms']==0xffffffff: continue
        arr=module(img_of.get(t['i'],''))
        if not arr: continue
        for idx in range(t['ms'],t['ms']+t['mc']):
            p=METHODS+idx*32; row=u(meta,p+20)&0xffffff
            if row and row<=len(arr) and arr[row-1]: addr_name.setdefault(arr[row-1], f"{t['name']}.{name(u(meta,p))}")
    # field offsets: Il2CppMetadataRegistration has fieldOffsetsCount==typeDefinitionsSizesCount==NT
    pat=struct.pack('<Q',NT); st=0; fo=None
    while True:
        r=pe.find(pat,st)
        if r<0: break
        st=r+1
        if q(pe,r+16)==NT:
            try: fo=q(pe,r+8); off(fo); break
            except Exception: fo=None
    field_off={}
    if fo:
        for t in types:
            if t['fs']==0xffffffff or not t['fc']: continue
            try:
                ptr=q(pe,off(fo)+8*t['i'])
                if not ptr: continue
                offs=struct.unpack_from('<%di'%t['fc'],pe,off(ptr))
                for k in range(t['fc']): field_off.setdefault(t['name'],{})[offs[k]]=name(u(meta,FIELDS+(t['fs']+k)*12))
            except Exception: pass
    pickle.dump((addr_name,field_off),open(CACHE,'wb'))
md=Cs(CS_ARCH_X86,CS_MODE_64); md.detail=False
def find(spec):
    tn,mn=spec.rsplit('.',1)
    return [(a,n) for n,a,_ in methods_of(tn) if n==mn and a]
def dis(a, own=None, maxlen=6000):
    code=pe[off(a):off(a)+maxlen]; out=[]
    for ins in md.disasm(code,a):
        s=f'{ins.address:x}: {ins.mnemonic} {ins.op_str}'
        m=re.search(r'0x([0-9a-f]+)$',ins.op_str)
        if ins.mnemonic=='call' and m: s+='   ; '+addr_name.get(int(m.group(1),16),'?')
        m=re.search(r'\[rip \+ 0x([0-9a-f]+)\]',ins.op_str)
        if m:
            t=ins.address+ins.size+int(m.group(1),16)
            try:
                if 'xmm' in ins.op_str and ins.mnemonic.endswith('ss'): s+=f'   ; float {struct.unpack_from("<f",pe,off(t))[0]:g}'
                elif 'xmm' in ins.op_str and ins.mnemonic.endswith('sd'): s+=f'   ; double {struct.unpack_from("<d",pe,off(t))[0]:g}'
            except Exception: pass
        m=re.search(r'\[r\w+ \+ 0x([0-9a-f]+)\]',ins.op_str)
        if m and own:
            o=int(m.group(1),16); hits=[f'{tn}.{field_off[tn][o]}' for tn in own if o in field_off.get(tn,{})]
            if hits: s+='   ; '+' / '.join(hits)
        out.append(s)
        if ins.mnemonic in('ret','int3') : break
    return out
if __name__=='__main__':
    own=[x for x in os.environ.get('OWN','TripodPlayerController,VolumetricLightBeamHD,SpotlightBeamBinding').split(',')]
    for spec in sys.argv[1:]:
        for a,n in find(spec):
            print(f'==== {spec} @ {a:#x}'); print('\n'.join(dis(a,own)))
