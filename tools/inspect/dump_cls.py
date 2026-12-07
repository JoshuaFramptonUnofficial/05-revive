"""Dump components of given classes (typetree borrowed from the mod) from a data dir, resolving PPtrs to names.
Usage: dump_cls.py MOD_BUNDLE DATA_DIR OUT_JSON CLASS[,CLASS] [files] [path-filter]"""
import sys, json, UnityPy
mod, data, out, want = sys.argv[1:5]; WANT=set(want.split(','))
files=sys.argv[5].split(',') if len(sys.argv)>5 and sys.argv[5] else ['globalgamemanagers','globalgamemanagers.assets','resources.assets']
flt=sys.argv[6] if len(sys.argv)>6 else ''
nodes={}
for o in UnityPy.load(mod).objects:
    if o.type.name=='MonoBehaviour':
        try: cn=o.read().m_Script.read().m_ClassName
        except Exception: continue
        if cn in WANT and cn not in nodes: nodes[cn]=o.serialized_type.node
env=UnityPy.load(*(f'{data}/{f}' for f in files))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
def res(v):
    if isinstance(v,dict):
        if set(v)=={'m_FileID','m_PathID'}:
            if not v['m_PathID']: return None
            try:
                for f in env.files.values():
                    o=f.objects.get(v['m_PathID']) if hasattr(f,'objects') else None
                    if o: return f"{o.type.name}:{o.peek_name() if o.type.name in ('AudioClip','GameObject','Material') else ''}#{v['m_PathID']}"
            except Exception: pass
            return f"#{v['m_PathID']}"
        return {k:res(x) for k,x in v.items()}
    if isinstance(v,list): return [res(x) for x in v]
    return v
R={}
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try: mb=o.read(check_read=False); cn=mb.m_Script.read().m_ClassName
    except Exception: continue
    if cn not in WANT: continue
    try: p=path_of(mb.m_GameObject.read())
    except Exception: p='?'
    if flt and flt not in p: continue
    try: tt=o.read_typetree(nodes=nodes[cn],check_read=False)
    except Exception as e: R.setdefault(cn+'_BAD',{})[f'{o.path_id} {p}']=str(e)[:80]; continue
    R.setdefault(cn,{})[f'{o.path_id} {p}']={k:res(v) for k,v in tt.items() if k not in('m_GameObject','m_Script','m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_EditorHideFlags','m_EditorClassIdentifier')}
json.dump(R,open(out,'w'),default=str,indent=1)
print({k:len(v) for k,v in R.items()})
