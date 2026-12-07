"""List components (MonoBehaviour class names) under GameObjects whose path matches a filter. Usage: list_comps.py DATA_DIR FILES PATHFILTER"""
import sys, UnityPy
data, files, flt = sys.argv[1:4]
env=UnityPy.load(*(f'{data}/{f}' for f in files.split(',')))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
rows=[]
for o in env.objects:
    if o.type.name!='GameObject': continue
    try: go=o.read(); p=path_of(go)
    except Exception: continue
    if flt not in p: continue
    comps=[]
    for c in go.m_Components:
        try:
            r=c.component if hasattr(c,'component') else c; co=r.read(); t=co.object_reader.type.name
            if t=='Transform': continue
            if t=='MonoBehaviour':
                try: t=co.m_Script.read().m_ClassName
                except Exception: t='MB?'
            comps.append(t)
        except Exception: pass
    rows.append((p,comps))
for p,c in sorted(rows): print(p.split('RisingTripod/')[-1][:90],'|',','.join(c))
