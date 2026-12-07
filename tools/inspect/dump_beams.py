"""Dump VolumetricLightBeamHD settings from a bundle (lights investigation)."""
import sys, UnityPy
env = UnityPy.load(sys.argv[1])
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name)
        t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
keys=None
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try:
        mb=o.read(); cn=mb.m_Script.read().m_ClassName
    except Exception: continue
    if not cn.startswith('VolumetricLightBeam'): continue
    tt=o.read_typetree()
    go=mb.m_GameObject.read()
    print(f'### {o.path_id} {cn} {path_of(go)}')
    for k,v in tt.items():
        if k.startswith('m_') and k not in('m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Script','m_EditorHideFlags','m_EditorClassIdentifier','m_Name','m_Enabled'): continue
        if k in('m_Name',): continue
        print('   ',k,'=',v if not isinstance(v,(dict,list)) else str(v)[:120])
