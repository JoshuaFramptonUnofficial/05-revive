"""Compare mod vs game serialized data for given classes (mod typetrees). Reports raw length and consumed bytes.
usage: cmp_game.py MOD_BUNDLE GAME_DATA OUT_JSON CLASSES [pathfilter-regex]"""
import sys,json,re,io,UnityPy
from UnityPy.helpers import TypeTreeHelper as T
from UnityPy.streams import EndianBinaryReader
mod,data,out,want=sys.argv[1:5]; WANT=set(want.split(',')); flt=re.compile(sys.argv[5]) if len(sys.argv)>5 else None
res={'mod':{},'game':{}}
nodes={}
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
def handle(env,key,usenodes):
    for o in env.objects:
        if o.type.name!='MonoBehaviour': continue
        try:
            mb=o.read(check_read=False); cn=mb.m_Script.read().m_ClassName
        except Exception: continue
        if cn not in WANT: continue
        if usenodes and cn not in nodes: nodes[cn]=o.serialized_type.node
        node=nodes.get(cn)
        if node is None: continue
        try: p=path_of(mb.m_GameObject.read())
        except Exception: p='?'
        if flt and not flt.search(p): continue
        raw=bytes(o.get_raw_data())
        r=EndianBinaryReader(raw,endian='<' if o.reader.endian=='<' else o.reader.endian)
        try:
            d=T.read_typetree(node,r,as_dict=True,check_read=False); used=r.Position
        except Exception as e:
            d={'ERR':str(e)}; used=-1
        d.pop('m_GameObject',None); d.pop('m_Script',None)
        res[key].setdefault(cn,{})[f'{o.path_id} {p}']={'_raw':len(raw),'_used':used,'_tail':raw[used:used+64].hex() if used>=0 else '', **d}
env=UnityPy.load(mod); handle(env,'mod',True); del env
files=['globalgamemanagers','globalgamemanagers.assets','resources.assets']
env=UnityPy.load(*(f'{data}/{f}' for f in files)); handle(env,'game',False)
def dflt(o):
    try: return str(o)
    except Exception: return repr(o)
json.dump(res,open(out,'w'),indent=0,default=dflt)
for k in res:
    for cn,v in res[k].items():
        for n,x in v.items(): print(k,cn,n[:90],'raw',x['_raw'],'used',x['_used'])
