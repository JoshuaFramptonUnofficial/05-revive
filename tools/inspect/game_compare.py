"""Read the game's own tripod components using typetrees borrowed from the mod bundle.
Usage: game_compare.py MOD_BUNDLE GAME_DATA_DIR OUT_JSON"""
import sys, json, UnityPy
mod, data, out = sys.argv[1:4]
WANT = {'VolumetricLerp','VolumetricLightBeamHD','TripodPlayerController','UberPodSwitcher','HeadLightsController','TripodSpotlightOptimizer','SpotlightLookAt'}
nodes = {}
for o in UnityPy.load(mod).objects:
    if o.type.name=='MonoBehaviour':
        try: cn=o.read().m_Script.read().m_ClassName
        except Exception: continue
        if cn in WANT and cn not in nodes: nodes[cn]=o.serialized_type.node
print('typetrees from mod:', sorted(nodes))
env = UnityPy.load(*(f'{data}/{f}' for f in ('globalgamemanagers','globalgamemanagers.assets','resources.assets')))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t:
        p.append(t.m_GameObject.read().m_Name)
        t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
res={}; bad={}
for o in env.objects:
    if o.type.name=='Light':
        try:
            l=o.read(); p=path_of(l.m_GameObject.read())
            if 'Spotlight' in p or 'AnimLightProps' in p or 'Spot Light' in p:
                res.setdefault('Light',{})[f'{o.path_id} {p}']={'intensity':l.m_Intensity,'range':l.m_Range,'angle':l.m_SpotAngle,'color':[l.m_Color.r,l.m_Color.g,l.m_Color.b],'enabled':l.m_Enabled}
        except Exception: pass
        continue
    if o.type.name!='MonoBehaviour': continue
    try:
        mb=o.read(check_read=False); cn=mb.m_Script.read().m_ClassName
    except Exception: continue
    if cn not in WANT: continue
    try: p=path_of(mb.m_GameObject.read())
    except Exception: p='?'
    try:
        tt=o.read_typetree(nodes=nodes[cn], check_read=True)
        res.setdefault(cn,{})[f'{o.path_id} {p}']={k:v for k,v in tt.items() if k not in('m_GameObject','m_Script','m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_EditorHideFlags','m_EditorClassIdentifier')}
    except Exception as e:
        bad[cn]=bad.get(cn,0)+1; res.setdefault(cn+'_UNREADABLE',{})[f'{o.path_id} {p}']=str(e)[:120]
json.dump(res,open(out,'w',encoding='utf8'),default=str,indent=0)
print({k:len(v) for k,v in res.items()}, 'bad', bad)
