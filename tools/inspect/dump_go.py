"""Print a GameObject hierarchy with components from a bundle. Usage: dump_go.py BUNDLE PATH_ID [DEPTH]"""
import sys, UnityPy
b, pid = sys.argv[1], int(sys.argv[2])
depth = int(sys.argv[3]) if len(sys.argv)>3 else 3
env = UnityPy.load(b)
objs = {o.path_id:o for o in env.objects}
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        n=t.m_GameObject.read().m_Name; p.append(n)
        t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
def dump(go, d, ind=0):
    print(' '*ind+f'[{go.object_reader.path_id}] {go.m_Name} active={go.m_IsActive}')
    for c in go.m_Components:
        try: o=c.component.read() if hasattr(c,'component') else c.read()
        except Exception: continue
        t=o.object_reader.type.name
        if t=='Transform': continue
        extra=''
        if t=='Light':
            extra=f' type={o.m_Type} intensity={o.m_Intensity} range={o.m_Range} angle={o.m_SpotAngle} color={o.m_Color} enabled={o.m_Enabled}'
        elif t in('MeshRenderer','SkinnedMeshRenderer','ParticleSystemRenderer'):
            extra=' mats='+','.join((m.read().m_Name if m.path_id else 'None') for m in o.m_Materials)+f' enabled={o.m_Enabled}'
        elif t=='MonoBehaviour':
            try: extra=' script='+o.m_Script.read().m_ClassName
            except Exception: pass
        print(' '*ind+'  -'+t+extra)
    if d>0:
        for ch in go.m_Transform.read().m_Children:
            dump(ch.read().m_GameObject.read(), d-1, ind+2)
go=objs[pid].read()
print('PATH',path_of(go))
dump(go,depth)
