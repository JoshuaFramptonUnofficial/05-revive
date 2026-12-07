"""Compare which storm GameObjects start active, mod vs donor 05 (edit the path filter inside). Run from the project root."""
import sys, UnityPy
def run(files,label):
    env=UnityPy.load(*files)
    for o in env.objects:
        if o.type.name!='GameObject': continue
        try: go=o.read(); t=go.m_Transform.read(); p=[]
        except Exception: continue
        tt=t
        try:
            while tt: p.append(tt.m_GameObject.read().m_Name); tt=tt.m_Father.read() if tt.m_Father.path_id else None
        except Exception: continue
        path='/'.join(reversed(p))
        if path.startswith('RisingTripod/StormObjects (1)') and path.count('/')<=3 and 'LightningPrefab' not in path:
            print(label,'active' if go.m_IsActive else 'INACTIVE',path.replace('RisingTripod/StormObjects (1)','SO'))
run(['release-2.0.0/source-bundle-1.3.1.bundle'],'MOD  ')
D=__import__('os').environ.get('WOTW_DONOR_DATA', 'donor/War of the Worlds_Data')
run([D+f for f in ('globalgamemanagers','globalgamemanagers.assets','sharedassets0.assets','level0')],'DONOR')
