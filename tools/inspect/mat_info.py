"""Dump a material from the source bundle by name: shader, keywords, floats, colours, textures. Usage: mat_info.py NAME [NAME...] (run from the project root)."""
import sys, json, UnityPy
env=UnityPy.load('release-2.0.0/source-bundle-1.3.1.bundle')
want=set(sys.argv[1:])
for o in env.objects:
    if o.type.name!='Material': continue
    m=o.read()
    if m.m_Name not in want: continue
    tt=o.read_typetree()
    sh=m.m_Shader.read()
    try: shn=sh.m_ParsedForm.m_Name
    except Exception: shn='?'
    sp=tt['m_SavedProperties']
    print('=====',m.m_Name,o.path_id,'shader',shn,'queue',tt['m_CustomRenderQueue'],'keywords',tt.get('m_ValidKeywords'),'tags',tt.get('stringTagMap'),'disabledPasses',tt.get('disabledShaderPasses'))
    fl={k:v for k,v in sp['m_Floats']}
    print('  floats',{k:round(v,3) for k,v in fl.items() if not k.startswith('unity_') })
    print('  colors',{k:[round(c,3) for c in (v['r'],v['g'],v['b'],v['a'])] for k,v in sp['m_Colors']})
    print('  texs',[k for k,v in sp['m_TexEnvs'] if v['m_Texture']['m_PathID']])
