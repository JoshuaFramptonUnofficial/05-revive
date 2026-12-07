"""Dump MonoBehaviour typetrees from a bundle (see the script for arguments)."""
import sys, UnityPy
env=UnityPy.load(sys.argv[1]); want=set(sys.argv[2].split(','))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name)
        t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
skip={'m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_EditorHideFlags','m_EditorClassIdentifier','m_Script'}
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try: mb=o.read(); cn=mb.m_Script.read().m_ClassName
    except Exception: continue
    if cn not in want: continue
    tt=o.read_typetree()
    try: print(f'### {o.path_id} {cn} {path_of(mb.m_GameObject.read())}')
    except Exception: print(f'### {o.path_id} {cn}')
    for k,v in tt.items():
        if k in skip: continue
        print('   ',k,'=',str(v)[:160])
