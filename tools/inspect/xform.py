"""Accumulate local transform offsets for named GameObjects in the mod and donor 05 (edit the name list inside)."""
import sys, UnityPy, math
def chain(go):
    out=[]; t=go.m_Transform.read()
    while t:
        g=t.m_GameObject.read(); out.append((g.m_Name,t.m_LocalPosition,t.m_LocalScale,t.m_LocalRotation)); t=t.m_Father.read() if t.m_Father.path_id else None
    return list(reversed(out))
def world(ch):
    # translation only with scale accumulation (rotation ignored except note)
    x=y=z=0.0; sx=sy=sz=1.0
    for n,p,s,r in ch:
        x+=p.x*sx; y+=p.y*sy; z+=p.z*sz; sx*=s.x; sy*=s.y; sz*=s.z
    return (round(x,1),round(y,1),round(z,1)),(round(sx,3),round(sy,3),round(sz,3))
def run(files,label,names):
    env=UnityPy.load(*files)
    for o in env.objects:
        if o.type.name!='GameObject': continue
        try: go=o.read(); ch=chain(go)
        except Exception: continue
        path='/'.join(c[0] for c in ch)
        if any(path.endswith(n) for n in names):
            print(label,path[-70:]); 
            for n,p,s,r in ch[-3:]: print('    ',n,(round(p.x,1),round(p.y,1),round(p.z,1)),'scale',(round(s.x,2),round(s.y,2),round(s.z,2)))
            print('    approx world offset from root, accumulated scale:',world(ch))
names=['RisingTripod/StormObjects (1)/LightningSounds','RisingTripod/StormObjects (1)/Thunder_And_Lightning (1)/lightning_bolt sky1 (1)','RisingTripod/StormObjects (1)/NewStorm','RisingTripod/StormObjects (1)/DistantThunder','RisingTripod/StormTarget']
run(['release-2.0.0/source-bundle-1.3.1.bundle'],'MOD',names)
D=__import__('os').environ.get('WOTW_DONOR_DATA', 'donor/War of the Worlds_Data')
run([D+f for f in ('globalgamemanagers','globalgamemanagers.assets','sharedassets0.assets','level0')],'DONOR',names)
