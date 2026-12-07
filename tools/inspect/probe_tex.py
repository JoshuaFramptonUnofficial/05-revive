"""Compare the probe's textures (size, format, mips) between the mod, donor 05 and the game. Run from the project root."""
import sys, UnityPy
def go_path(go):
    p=[]
    try:
        t=go.m_Transform.read()
        while t: p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    except Exception: return ''
    return '/'.join(reversed(p))
def run(files,label,rootname):
    env=UnityPy.load(*files)
    seen={}
    for o in env.objects:
        if o.type.name not in ('SkinnedMeshRenderer','MeshRenderer'): continue
        try: r=o.read(); p=go_path(r.m_GameObject.read())
        except Exception: continue
        if not p.startswith(rootname): continue
        for m in r.m_Materials:
            if not m.path_id: continue
            try: mat=m.read()
            except Exception: continue
            try: shn=mat.m_Shader.read().m_ParsedForm.m_Name
            except Exception: shn='?'
            for k,v in mat.m_SavedProperties.m_TexEnvs:
                if v.m_Texture.path_id:
                    try: t=v.m_Texture.read()
                    except Exception: continue
                    key=(mat.m_Name,k,t.m_Name)
                    if key in seen: continue
                    seen[key]=1
                    fmt=getattr(t,'m_TextureFormat',None)
                    print(f'{label} {p.split("/")[-1][:24]:24} mat={mat.m_Name[:24]:24} {shn[:26]:26} {k[:18]:18} tex={t.m_Name[:30]:30} {t.m_Width}x{t.m_Height} fmt={fmt} mips={t.m_MipCount} streamed={bool(getattr(t,"m_StreamData",None) and t.m_StreamData.size)}')
run(['release-2.0.0/source-bundle-1.3.1.bundle'],'MOD  ','2005-Probe-Visual')
D=__import__('os').environ.get('WOTW_DONOR_DATA', 'donor/War of the Worlds_Data')
run([D+f for f in ('globalgamemanagers','globalgamemanagers.assets','sharedassets0.assets','level0')],'DONOR','Probe/')
G=__import__('os').environ.get('WOTW_GAME_DATA', 'game/War of the Worlds_Data')
run([G+f for f in ('globalgamemanagers','globalgamemanagers.assets','resources.assets')],'GAME ','Probe/')
