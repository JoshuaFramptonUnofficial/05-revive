"""Pick the 05 functions to decompile: python -I pick05.py out.tsv  (reads analysis/data/05-code/names.tsv)."""
import re,sys
CL=set('Lightning lightning_bolt LightningTimer RandomLightning RandomLightningAdvanced LightningBoltHandler AlienController CageLogic CageTrigger GrabNPC GrabbableHuman TentacleController TentacleBehavior NewTentacleBehavior TripodRiseManager TripodRiseNetSync RisingSequenceSync AlienRootPlayerControlledSync Stormer VladStorm'.split())
NEST=re.compile(r'^<(TripodRiseOverHill|TentacleInitialization|TentacleGrabbing|TentacleComeOut|StartStorm|Storm|Stormey|UberSpawn|SmokesRise|tentaclemesh)>d__\d+\.MoveNext$')
UB=re.compile(r'(?i)uber|lamp|nightvision|NightVision')
out=[]
for l in open('analysis/data/05-code/names.tsv',encoding='utf-8'):
    a,n=l.rstrip('\n').split('\t'); c=n.split('.')[0] if not n.startswith('<') else ''
    cls=n.rsplit('.',1)[0]; 
    if cls in CL or NEST.match(n) or (cls.startswith('TripodAIController') and UB.search(n)) or (cls=='TripodPlayerController' and UB.search(n)):
        out.append((a,n))
open(sys.argv[1],'w').write(''.join('%s\t%s\n'%x for x in out)); print(len(out))
