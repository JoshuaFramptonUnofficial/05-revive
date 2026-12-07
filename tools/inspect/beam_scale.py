"""World scale/aspect (as CacheUberBeams1106 computes) for VolumetricLightBeamHD objects. Usage: beam_scale.py FILE [FILE...] (filter: Head)"""
import sys, UnityPy, math
def quat(q):
    x,y,z,w=q.x,q.y,q.z,q.w
    return [[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
def mm(A,B): return [[sum(A[i][k]*B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
def diag(a,b,c): return [[a,0,0],[0,b,0],[0,0,c]]
env=UnityPy.load(*sys.argv[1:])
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try:
        mb=o.read(check_read=False)
        if mb.m_Script.read().m_ClassName!='VolumetricLightBeamHD': continue
        go=mb.m_GameObject.read()
    except Exception: continue
    t=go.m_Transform.read(); M=diag(1,1,1); names=[]; chain=[]
    while t:
        names.append(t.m_GameObject.read().m_Name); chain.append(t)
        t=t.m_Father.read() if t.m_Father.path_id else None
    for t in reversed(chain):
        s=t.m_LocalScale; M=mm(mm(M,quat(t.m_LocalRotation)),diag(s.x,s.y,s.z))
    p='/'.join(reversed(names))
    if '/Head/' not in p or 'Ragdoll' in p: continue
    sc=[math.sqrt(sum(M[i][j]**2 for i in range(3))) for j in range(3)]; asp=sc[2]/max(sc[0],sc[1])
    loc=[(round(c.m_LocalScale.x,3),round(c.m_LocalScale.y,3),round(c.m_LocalScale.z,3)) for c in reversed(chain) if (c.m_LocalScale.x,c.m_LocalScale.y,c.m_LocalScale.z)!=(1,1,1)]
    print(f'{p[-70:]:70s} lossy=({sc[0]:.4g},{sc[1]:.4g},{sc[2]:.4g}) aspect={asp:.4g} nonunit={loc}')
