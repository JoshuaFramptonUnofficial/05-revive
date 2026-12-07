"""Dump the game's tripod audio wiring: UberPodSwitcher audio fields, TripodAIController walk sources, tripod AudioSources with clip names."""
import sys, json, UnityPy
mod, data, out = sys.argv[1:4]
WANT={'UberPodSwitcher','TripodAIController','TripodRiseManager','TrueAudio','ProbeLogic'}
nodes={}
for o in UnityPy.load(mod).objects:
    if o.type.name=='MonoBehaviour':
        try: cn=o.read().m_Script.read().m_ClassName
        except Exception: continue
        if cn in WANT and cn not in nodes: nodes[cn]=o.serialized_type.node
env=UnityPy.load(*(f'{data}/{f}' for f in (sys.argv[4].split(',') if len(sys.argv)>4 else ('globalgamemanagers','globalgamemanagers.assets','resources.assets'))))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name)
        t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
def nm(pp):
    try:
        if not pp.path_id: return None
        o=pp.read(); return f'{o.object_reader.type.name}:{getattr(o,"m_Name","")}'
    except Exception as e: return f'?{pp.path_id}'
res={}
for o in env.objects:
    t=o.type.name
    if t=='AudioSource':
        try:
            a=o.read(); p=path_of(a.m_GameObject.read())
        except Exception: continue
        if not any(s in p for s in ('ripod','Uber','Elde','uber','elde','robe')): continue
        res.setdefault('AudioSource',{})[f'{o.path_id} {p}']={'en':a.m_Enabled,'clip':nm(a.m_Resource) if hasattr(a,'m_Resource') else nm(a.m_audioClip),'mute':a.Mute,'loop':a.Loop,'poa':a.m_PlayOnAwake,'vol':a.m_Volume,'max':a.MaxDistance}
    elif t=='MonoBehaviour':
        try: mb=o.read(check_read=False); cn=mb.m_Script.read().m_ClassName
        except Exception: continue
        if cn not in WANT: continue
        try: p=path_of(mb.m_GameObject.read())
        except Exception: p='?'
        try: tt=o.read_typetree(nodes=nodes[cn],check_read=False)
        except Exception as e: res.setdefault(cn+'_BAD',{})[f'{o.path_id} {p}']=str(e)[:100]; continue
        keep={}
        for k in ('FarWalk','UberFarWalk','Engine','enginecloseup','isUber','walkingsounds','walksources','myAudioSource','Starter','StartSound','StopSound','DeathSound','Movin','istentacle'):
            if k in tt: keep[k]=tt[k]
        res.setdefault(cn,{})[f'{o.path_id} {p}']=keep
# resolve clip ids in UberPodSwitcher
json.dump(res,open(out,'w'),default=str,indent=1)
print({k:len(v) for k,v in res.items()})
# resolve probe clip refs to names
for k,v in res.get('ProbeLogic',{}).items():
    for f in ('StartSound','StopSound','DeathSound'):
        pid=v.get(f,{}).get('m_PathID')
        if pid:
            for fl in env.files.values():
                o=getattr(fl,'objects',{}).get(pid) if hasattr(fl,'objects') else None
                if o and o.type.name=='AudioClip': v[f]=f'{pid} {o.peek_name()}'; break
json.dump(res,open(out,'w'),default=str,indent=1)
