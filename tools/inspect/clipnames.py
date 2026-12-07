"""Resolve AudioClip path ids to names and list every clip in a bundle. Usage: clipnames.py BUNDLE ID [ID...]"""
import sys, UnityPy
b=sys.argv[1]; ids=[int(x) for x in sys.argv[2:]]
env=UnityPy.load(b)
objs={o.path_id:o for o in env.objects}
for i in ids:
    o=objs.get(i)
    if not o: print(i,'MISSING'); continue
    try: n=o.peek_name()
    except Exception: n='?'
    print(i,o.type.name,n)
print('--- all AudioClips')
for o in env.objects:
    if o.type.name=='AudioClip':
        print(o.path_id,o.peek_name())
