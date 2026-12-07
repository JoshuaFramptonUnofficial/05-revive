"""Find game methods (tripod-related classes) that call AudioSource.set_clip / set_mute / Play on walk/engine sources."""
import sys, os, re
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import dis108
from il2cpp108 import types, methods_of
cls=sorted({t['name'] for t in types if re.search(r'Tripod|Uber|Legacy|Elde|TrueAudio',t['name'])})
for c in cls:
    for n,a,_ in methods_of(c):
        if not a: continue
        try: L=dis108.dis(a,[c],maxlen=20000)
        except Exception: continue
        txt='\n'.join(L)
        if 'AudioSource.set_clip' in txt or re.search(r'\.(walksources|walkingsounds|FarWalk|Engine|enginecloseup|UberFarWalk)\b',txt):
            calls=sorted({m for m in re.findall(r'; (AudioSource\.\w+)',txt)})
            flds=sorted(set(re.findall(r'; \w+\.(walksources|walkingsounds|FarWalk|Engine|enginecloseup|UberFarWalk|enginerunning)\b',txt)))
            if calls or flds: print(f'{c}.{n}', calls, flds)
