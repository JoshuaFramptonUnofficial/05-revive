"""World positions (relative to the prefab root) of named bones, for the mod and the donor.
Usage: bone_world.py ROOTNAME NAME_REGEX FILE [FILE...]  e.g. bone_world.py 2005TripodRestored '^Hips_Arm' bundle"""
import sys,re,UnityPy
root,rx=sys.argv[1:3]; files=sys.argv[3:]
env=UnityPy.load(*files)
def q2m(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return [[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
def mm(a,b): return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def mv(m,v): return [sum(m[i][j]*v[j] for j in range(3)) for i in range(3)]
pat=re.compile(rx)
for o in env.objects:
    if o.type.name!='GameObject': continue
    try: g=o.read()
    except Exception: continue
    if not pat.search(g.m_Name): continue
    chain=[]; t=g.m_Transform.read()
    while True:
        chain.append(t)
        if not t.m_Father.path_id: break
        t=t.m_Father.read()
    names=[c.m_GameObject.read().m_Name for c in reversed(chain)]
    if names[0]!=root: continue
    pos=[0,0,0]; M=[[1,0,0],[0,1,0],[0,0,1]]   # full linear part (rotation*scale) of the parent chain
    for c in list(reversed(chain))[1:]:
        lp=[c.m_LocalPosition.x,c.m_LocalPosition.y,c.m_LocalPosition.z]
        d=mv(M,lp); pos=[pos[i]+d[i] for i in range(3)]
        S=[[c.m_LocalScale.x,0,0],[0,c.m_LocalScale.y,0],[0,0,c.m_LocalScale.z]]
        M=mm(M,mm(q2m(c.m_LocalRotation),S))
    sc=[sum(M[i][j]**2 for i in range(3))**.5 for j in range(3)]
    print(g.m_Name.ljust(24),[round(p,1) for p in pos],'scale',[round(s,2) for s in sc],'/'.join(names[-3:-1]))
