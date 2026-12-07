"""List the game's own transparent effect materials with fog flag, render queue and sort priority (edit the name regex inside)."""
import sys, UnityPy, re
G=__import__('os').environ.get('WOTW_GAME_DATA', 'game/War of the Worlds_Data')
env=UnityPy.load(*(f'{G}/{f}' for f in ('globalgamemanagers','globalgamemanagers.assets','resources.assets')))
rx=re.compile(r'storm|cloud|smoke|fog|tornado|rain|weather',re.I)
n=0
for o in env.objects:
    if o.type.name!='Material': continue
    try: m=o.read(); tt=o.read_typetree()
    except Exception: continue
    if not rx.search(m.m_Name): continue
    fl=dict(tt['m_SavedProperties']['m_Floats'])
    try: shn=m.m_Shader.read().m_ParsedForm.m_Name
    except Exception: shn='?'
    if 'SurfaceType' in fl and fl.get('_SurfaceType')==1 or '_EnableFogOnTransparent' in fl:
        print(f"{m.m_Name[:34]:34} {shn[:34]:34} q={tt['m_CustomRenderQueue']} RQT={fl.get('_RenderQueueType')} fog={fl.get('_EnableFogOnTransparent')} sortPrio={fl.get('_TransparentSortPriority')} zw={fl.get('_TransparentZWrite')} prepass={fl.get('_TransparentDepthPrepassEnable')}"); n+=1
    if n>45: break
