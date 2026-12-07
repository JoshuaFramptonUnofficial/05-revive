"""List the TripodFingerChains chains of the mod tripod: start/end bone paths, chain length, local transforms.
Usage: finger_bones.py BUNDLE  (project root, venv python -I)"""
import sys, UnityPy
env=UnityPy.load(sys.argv[1]); objs={o.path_id:o for o in env.objects}
fc=[o for o in objs.values() if o.type.name=='MonoBehaviour' and o.path_id==-1761420645069597822][0].read_typetree()
def tpath(pid):
    t=objs[pid].read(); parts=[]
    while True:
        parts.append(t.m_GameObject.read().m_Name)
        if not t.m_Father.path_id: break
        t=t.m_Father.read()
    return '/'.join(reversed(parts))
def chain(pid):
    out=[]; t=objs[pid].read()
    while True:
        g=t.m_GameObject.read(); lp=t.m_LocalPosition; ls=t.m_LocalScale
        out.append((g.m_Name,(round(lp.x,3),round(lp.y,3),round(lp.z,3)),(round(ls.x,2),round(ls.y,2),round(ls.z,2)),g.m_IsActive))
        if not t.m_Children: break
        t=t.m_Children[0].read()
    return out
for i,c in enumerate(fc['chains']):
    s=c['startBone']['m_PathID']; e=c['endBone']['m_PathID']
    print(i,tpath(s)[-90:],'end' ,tpath(e)[-40:] if e else None)
    for n in chain(s): print('     ',n)
