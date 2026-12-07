"""Dump the storm particle systems, materials and VFX in the mod bundle. Run from the project root."""
import sys, json, UnityPy
env=UnityPy.load('release-2.0.0/source-bundle-1.3.1.bundle'); objs={o.path_id:o for o in env.objects}
def gopath(go):
    p=[]
    try: t=go.m_Transform.read()
    except Exception: return ''

    while t:
        p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
roots={'Storm HQ','Blizzard VFX','Snow VFX','Rain VFX','Heave Snow HQ','Near Snow HQ'}
for o in env.objects:
    if o.type.name!='GameObject': continue
    try: go=o.read(); p=gopath(go)
    except Exception: continue
    if not p: continue
    if not (p.startswith('RisingTripod/StormObjects (1)') and 'LightningPrefab' not in p and 'Sinkhole' not in p) and p not in roots: continue
    print('##',p.replace('RisingTripod/StormObjects (1)','SO'), 'active=',go.m_IsActive, 'layer',go.m_Layer)
    for c in go.m_Components:
        r=c.component if hasattr(c,'component') else c
        co=r.read(); t=co.object_reader.type.name
        if t=='ParticleSystemRenderer':
            ms=[(m.read().m_Name if m.path_id else None) for m in co.m_Materials]
            sh=[]
            for m in co.m_Materials:
                if m.path_id:
                    mm=m.read(); 
                    try: sh.append((mm.m_Shader.read().m_ParsedForm.m_Name, mm.m_CustomRenderQueue))
                    except Exception: sh.append('?')
            print('   PSR mats',ms,sh,'sortMode',co.m_SortMode,'sortFudge',co.m_SortingFudge,'order',co.m_SortingOrder,'renderMode',co.m_RenderMode)
        elif t=='ParticleSystem':
            tt=co.object_reader.read_typetree()
            ini=tt.get('InitialModule',{}); 
            print('   PS looping',tt.get('looping'),'dur',tt.get('lengthInSec'),'delay',tt.get('startDelay'),'prewarm',tt.get('prewarm'),'simSpace',ini.get('moveWithTransform'),'startColor',ini.get('startColor',{}).get('maxColor'),'colOverLife',tt.get('ColorModule',{}).get('enabled'))
        elif t=='VisualEffect':
            tt=co.object_reader.read_typetree(); print('   VFX asset',tt.get('m_Asset'),'rendering',tt.get('m_RenderingMode') if 'm_RenderingMode' in tt else '')
        elif t=='MonoBehaviour':
            try: print('   MB',co.m_Script.read().m_ClassName)
            except Exception: pass
