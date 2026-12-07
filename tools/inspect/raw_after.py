"""Read the fields the game's UberPodSwitcher gained after the mod bundle's typetree was authored (the red-lamp fields).
The game ships no typetrees, so the new fields are parsed by hand from the raw bytes that follow `ubers`.
Usage: raw_after.py MOD_BUNDLE GAME_DATA_DIR  (run from the project root with tools/venv python -I)"""
import sys, struct, UnityPy
mod, data = sys.argv[1:3]
node=None
for o in UnityPy.load(mod).objects:
    if o.type.name=='MonoBehaviour':
        try:
            if o.read().m_Script.read().m_ClassName=='UberPodSwitcher': node=o.serialized_type.node; break
        except Exception: pass
env=UnityPy.load(*(f'{data}/{f}' for f in ('globalgamemanagers','globalgamemanagers.assets','resources.assets')))
def path_of(go):
    p=[]; t=go.m_Transform.read()
    while t: p.append(t.m_GameObject.read().m_Name); t=t.m_Father.read() if t.m_Father.path_id else None
    return '/'.join(reversed(p))
for o in env.objects:
    if o.type.name!='MonoBehaviour': continue
    try: mb=o.read(check_read=False)
    except Exception: continue
    try:
        if mb.m_Script.read().m_ClassName!='UberPodSwitcher': continue
    except Exception: continue
    raw=bytes(o.get_raw_data()); print('== UberPodSwitcher',o.path_id,path_of(mb.m_GameObject.read()),'raw bytes',len(raw))
    # old layout ends ... 'original'(PPtr) 'ubers'(PPtr) 'UberScale'(float) ; new data sits between 'ubers' and the tail
    tt=o.read_typetree(nodes=node,check_read=False) if False else None
    # locate the 'ubers' PPtr by scanning for it in the old-layout read of the first bytes
    try: old=o.read_typetree(nodes=node,check_read=False)
    except Exception as e: old=None
    if old:
        pid=old['ubers']['m_PathID']; print(' old-layout ubers pathID',pid)
        pat=struct.pack('<q',pid); at=raw.find(pat)
        print(' ubers found at byte',at)
        tail=raw[at+8:]
        print(' bytes after ubers:',len(tail))
        # parse: int32 count + PPtr[count] (12 bytes each), Color(4 floats), float, float, int32 count + PPtr[count], then the rest
        i=0; cnt=struct.unpack_from('<i',tail,i)[0]; i+=4
        print(' UberRedSpotlights1118: count',cnt)
        if 0<=cnt<64:
            for k in range(cnt): print('    ',struct.unpack_from('<iq',tail,i)); i+=12
            col=struct.unpack_from('<4f',tail,i); i+=16; print(' uberSpotlightColor',[round(c,4) for c in col])
            f1,f2=struct.unpack_from('<2f',tail,i); i+=8; print(' uberRedBrightnessComp1118',f1,' uberRedMaxBoost1118',f2)
            cnt2=struct.unpack_from('<i',tail,i)[0]; i+=4; print(' UberRedHoodLights1118: count',cnt2)
            for k in range(min(cnt2,64)): print('    ',struct.unpack_from('<iq',tail,i)); i+=12
            print(' remaining',len(tail)-i,'bytes',tail[i:i+16].hex())
