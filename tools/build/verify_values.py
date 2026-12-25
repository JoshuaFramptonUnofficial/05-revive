"""Check that every fix's final VALUE is present in a built bundle (verify_diff.py only counts changed objects and cannot see a
fix overwritten by a later fix on the same object: that happened in test-e, 28 Nov). Usage: verify_values.py BUILT_BUNDLE [movie|og]
Add a line to CHECKS whenever build_201.py gains a fix. Each check: (path_id, [(key path..., expected)])."""
import sys, UnityPy, os, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_p3a
EDITION = sys.argv[2] if len(sys.argv) > 2 else 'movie'
env = UnityPy.load(sys.argv[1]); objs = {o.path_id: o for o in env.objects}
def get(tt, path):
    for k in path: tt = tt[k]
    return tt
def floats(tt, key):
    return [v for k, v in tt['m_SavedProperties']['m_Floats'] if k == key]
def _p11_pcm_bytes(pid):
    import array, io, wave
    w = wave.open(io.BytesIO(b''.join(objs[pid].read().samples.values())))
    a = array.array('h'); raw = w.readframes(w.getnframes()); a.frombytes(raw[:len(raw) - len(raw) % 2]); return a
def _p11_keys(c): return c['curve']['m_Curve'] if isinstance(c['curve'], dict) else c['curve']   # position-curve keyframes
def _p11_level_ok(pid):   # P11/HO1 recall horn: Loud3s matched to 05close1 (-7.5 dBFS target), peak near -1 dBFS ceiling (silent tail keeps whole-clip RMS ~-13.8..-16.1 dB)
    import math
    a = _p11_pcm_bytes(pid); s = a[::3]; db = lambda x: 20 * math.log10(x / 32768.0)
    r, p = db(math.sqrt(sum(x * x for x in s) / len(s))), db(max(abs(x) for x in a))
    return -17.0 < r < -9.5 and p <= -0.4
def _ho3_close_ok(pid):   # HO3 close horns 05close2..8: Loud3s level-matched to 05close1 (-7.5 dBFS target), peak near -1 dBFS ceiling
    import math
    a = _p11_pcm_bytes(pid); s = a[::3]; db = lambda x: 20 * math.log10(x / 32768.0)
    r, p = db(math.sqrt(sum(x * x for x in s) / len(s))), db(max(abs(x) for x in a))
    return -12.5 < r < -8.5 and p <= -0.4
def _noshell_pid(tag):
    import hashlib
    return int.from_bytes(hashlib.md5(('p05-no-shell:' + tag).encode()).digest()[:8], 'little', signed=True)
def _rise_timer_pid(tag):
    return int.from_bytes(hashlib.md5(('p05-rise-hotstart-timer:' + tag).encode()).digest()[:8], 'little', signed=True)
def _v5_pid(tag):   # test-v05 components (build_201.py _v5_pid)
    return int.from_bytes(hashlib.md5(('p05-v05:' + tag).encode()).digest()[:8], 'little', signed=True)
def tree_go_name(tid): return objs[objs[tid].read_typetree()['m_GameObject']['m_PathID']].read_typetree()['m_Name']
def _tk1_counts():
    n = {}
    for o in env.objects:
        if o.type.name == 'MonoBehaviour' and o.serialized_type.node and any(c.m_Name == 'sparesFriendlyMilitary' for c in o.serialized_type.node.m_Children):
            v = o.read_typetree()['sparesFriendlyMilitary']; n[v] = n.get(v, 0) + 1
    return n
def _cr2_ok(t):
    starts, jump = [], 0.0
    for c in t['m_PositionCurves']:
        if not c['path'].startswith('Middle/') or c['path'].startswith('Middle/polySurface562'): continue   # 562: curves without an object
        k = _p11_keys(c); y0 = k[0]['value']['y']
        if k[0]['time'] != 0.0 or k[1]['value'] != k[0]['value'] or any(b['time'] <= a['time'] for a, b in zip(k, k[1:])): return False
        starts.append(k[1]['time']); jump = max(jump, max(x['value']['y'] for x in k) - y0)
    return len(starts) == 272 and min(starts) < 0.05 and abs(max(starts) - 0.35) < 1e-3 and jump * 18.909 < 0.9
CHECKS = [
    ('U7 second UberpodHeadForcer on the root: headToReplace null, mesh and materials kept', _noshell_pid('forcer'), lambda t: t['headToReplace']['m_PathID'] == 0 and t['m_GameObject']['m_PathID'] == -7137157649955446730 and t['UberPodHeadMesh']['m_PathID'] != 0),
    ('U7 original UberpodHeadForcer still points at the head (Uberpod head swap)', -4069670275023065964, lambda t: t['headToReplace']['m_PathID'] == 3116433708814399686),
    ('U7 root GameObject lists the new forcer', -7137157649955446730, lambda t: _noshell_pid('forcer') in [c['component']['m_PathID'] for c in t['m_Component']]),
    ('U7 VFX Storm runtime version 43', -2592923803928798439, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX OrangeFluid runtime version 43', -7737207190434756539, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX smoke runtime version 43', -7412899072097503040, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX Dust runtime version 43', -7407215549798381425, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX BloodSpray runtime version 43', -335994632752656935, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX UNI_LaserBeam runtime version 43', 4718260898062237163, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX CreativeLight_HeatWave runtime version 43', 5023620187324449439, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX DustBlow runtime version 43', 6199566302181987597, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX Butterfly_Flock runtime version 43', 8139008128354229544, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 VFX Leaves_Falling runtime version 43', 8874632173376506202, lambda t: t['m_Infos']['m_RuntimeVersion'] == 43),
    ('U7 texture T_Storm_1_Render streaming off', -8916687446854641730, lambda t: not t['m_StreamingMipmaps']),
    ('U7 texture T_Storm_1_Motion streaming off', -8671402995783633000, lambda t: not t['m_StreamingMipmaps']),
    ('U7 texture WispySmoke03b streaming off', -7710729333132861649, lambda t: not t['m_StreamingMipmaps']),
    ('U7 texture cloud3 streaming off', -868931341642249983, lambda t: not t['m_StreamingMipmaps']),
    ('U7 texture T_SmokePortal streaming off', 2504696263614817220, lambda t: not t['m_StreamingMipmaps']),
    ('N4 uber enginecloseup restored (fix 1 superseded 3 Dec)', 3198064165557613963, lambda t: objs[t['enginecloseup']['m_PathID']].read().m_Name == 'tripod_walk_redux'),
    ('N4 sicksound 05drunkwalk', -7847938041944315642, lambda t: t['sicksound']['m_PathID'] == 7746555519944406013),
    ('N4 deadsound null', -7847938041944315642, lambda t: t['deadsound']['m_PathID'] == 0),
    ('N2 EldeUber list = nonRagdollBones', 5230896124508966523, lambda t: [p['m_PathID'] for p in t['nonRagdollBonesEldeUber']] == [p['m_PathID'] for p in t['nonRagdollBones']] and len(t['nonRagdollBones']) == 95),
    ('N1 prewarm park position moved underground', -1584121852956033815, lambda t: t['m_Father']['m_PathID'] == 0 and abs(t['m_LocalPosition']['y'] - (-5000.0)) < 1e-3 and abs(t['m_LocalPosition']['x'] - 199.0670166015625) < 1e-3 and abs(t['m_LocalPosition']['z'] - (-477.5750732421875)) < 1e-3),
    ('3 fog M_Storm_1', -6628243403970353085, lambda t: floats(t, '_EnableFogOnTransparent') == [1.0] and '_ENABLE_FOG_ON_TRANSPARENT' in t['m_ValidKeywords']),
    ('3 fog M_SmokePortal', -2103877481559300988, lambda t: floats(t, '_EnableFogOnTransparent') == [1.0] and '_ENABLE_FOG_ON_TRANSPARENT' in t['m_ValidKeywords']),
    ('12 storm queue M_Storm_1', -6628243403970353085, lambda t: floats(t, '_RenderQueueType') == [3.0] and t['m_CustomRenderQueue'] == 2750 and floats(t, '_ExcludeFromTUAndAA') == [0.0]),
    ('12 storm queue M_SmokePortal', -2103877481559300988, lambda t: floats(t, '_RenderQueueType') == [3.0] and t['m_CustomRenderQueue'] == 2750),
    ('4 DistantThunder', -1746506405342156624, lambda t: t['MaxDistance'] == 10000.0 and t['Priority'] == 0),
    ('4b LightningSounds', 859355710557206671, lambda t: t['MaxDistance'] == 6000.0 and t['Priority'] == 0),
    ('5 finger chains', -1761420645069597822, lambda t: len(t['chains']) == 6 and t['bonesAreAnimated'] == 0),
    ('5b trackers empty', -7331443826777326356, lambda t: len(t['trackers']) == 0),
    ('6 uber horn banks = the 2005 clips (25 Dec)', -7847938041944315642, lambda t: t['UberHornClose'] == t['healthyhorns'] and len(t['UberHornDistant']) == 8 and all(x in t['distanthorns'] for x in t['UberHornDistant'])),
    ('7 HumansInCages[15] figure', -2084668369288665548, lambda t: t['HumansInCages'][15]['m_PathID'] == 5019747067920670272),
    ('10 freeLookKey Alt', -2084668369288665548, lambda t: t['freeLookKey'] == 308),
    ('8 cage npcs 6 null + 7', -5561569826777952870, lambda t: len(t['npcs']) == 13 and [x['m_PathID'] for x in t['npcs'][:6]] == [0] * 6),
    ('9 harvest target', -2768898944031174830, lambda t: (round(t['m_LocalPosition']['x'], 2), round(t['m_LocalPosition']['y'], 2), round(t['m_LocalPosition']['z'], 2)) == (-0.71, -6.6, -6.46)),
    ('11 storm target', -8798360544998238997, lambda t: round(t['m_LocalPosition']['x'], 1) == 871.5),
    ('13 right sucker offscreen', 3702593883945516511, lambda t: bool(t['m_UpdateWhenOffscreen'])),
    ('14 alien gait shake 0', -1056659070980604316, lambda t: t['gaitCameraShake'] == 0),
    ('P2a head rotation', 5795712317114935082, lambda t: t['m_LocalRotation']['y'] == 0 and t['m_LocalRotation']['z'] == 0),
    ('P6-D3 probe joint star (Bone.021 -> head)', -7872513333285092768, lambda t: t['m_ConnectedBody']['m_PathID'] == -4438289338571809296 and t['m_Anchor'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and abs(t['m_ConnectedAnchor']['y'] + 1.004338) < 1e-4),
    ('P6-D3 probe head joint -> Armature (1)', 8480446338550773045, lambda t: t['m_ConnectedBody']['m_PathID'] == 5392128580021417767 and abs(t['m_Anchor']['z'] + 2.580631) < 1e-4),
    ('P6-D3 tentacle joint star (Bone.031 -> head)', 6013859588717431018, lambda t: t['m_ConnectedBody']['m_PathID'] == 2826312150328676186 and abs(t['m_ConnectedAnchor']['y'] + 3.844814) < 1e-4),
    ('P6-D3 tentacle head joint -> Armature', 5941241664848699920, lambda t: t['m_ConnectedBody']['m_PathID'] == 6552228426118629355 and abs(t['m_Anchor']['y'] + 5.864332) < 1e-4),
    ('P2b hum Movin', 8228390078299712703, lambda t: t['Movin']['m_PathID'] == -7903021005161379560),
    ('P2b hum source loop', -7903021005161379560, lambda t: bool(t['Loop']) and t['MaxDistance'] == 40.0),
    ('P4 probe hum clip probeHover_v2', -7903021005161379560, lambda t: t['m_Resource']['m_PathID'] == 4745424344047311122 and bool(t['Loop'])),
    ('P3 steel', 5136053055696968417, lambda t: floats(t, '_Metallic') == [1.0] and abs(floats(t, '_Smoothness')[0] - 0.82) < 1e-4 and abs(floats(t, '_NormalScale')[0] - 0.25) < 1e-4),
    ('P3-R red opt-out adapter', -4754608537027229208, lambda t: t['m_Enabled'] == 0 and t['definition']['m_PathID'] == -8390724795833241122),
    # creatureId = the edition's mod id + ':tripod' (ModCatalog.Validate: creatureId must start with "mod.id:"; 6 Dec 2026)
    ('P3-R red opt-out definition', -8390724795833241122, lambda t: t['searchlightColor']['a'] == 1.0 and t['creatureId'] == 'legacy05.module3-active-26369083' + ('-og' if EDITION == 'og' else '') + ':tripod'),
    ('P3-R adapter on root', -7137157649955446730, lambda t: any(c['component']['m_PathID'] == -4754608537027229208 for c in t['m_Component'])),
    ('P3-R preload', 1, lambda t: -4754608537027229208 in [p['m_PathID'] for p in t['m_PreloadTable'][:dict(map(tuple, t['m_Container']))['tripod-restored']['preloadSize']]]),
] + [
    ('P4-L5 hole volume on Sinkhole', -6765051129927284104, lambda t: any(c['component']['m_PathID'] == 8008599845390615752 for c in t['m_Component'])),
    ('P4-L5 hole volume passes', 8008599845390615752, lambda t: t['injectionPoint'] == 7 and [r['data']['depthCompareFunction'] for r in t['references']['RefIds']] == [4, 5, 4]),
    ('P4-L5 chunk layer 22', -7017711796523689822, lambda t: t['m_Layer'] == 22),
    ('P4-L5 sides layer 22', -2682641409080390059, lambda t: t['m_Layer'] == 22),
    ('P4-L5 mask layer 2', -2798785773610967068, lambda t: t['m_Layer'] == 2),
    ('P4-L5 preload', 1, lambda t: 8008599845390615752 in [p['m_PathID'] for p in t['m_PreloadTable']]),
    ('P4-L1 uber Light L1', 7815622613621859278, lambda t: abs(t['m_Intensity'] - 225e6/130.6) < 1),
    ('P4-L1 uber Light R1', -9026529424399761848, lambda t: abs(t['m_Intensity'] - 225e6/130.6) < 1),
    ('P4-L1 uber Light L2', 4084725603133423549, lambda t: abs(t['m_Intensity'] - 225e6/130.6) < 1),
    ('P4-L1 uber Light R2', -8735209058695867225, lambda t: abs(t['m_Intensity'] - 225e6/130.6) < 1),
    ('P4-L1 uber Light C', 2008527662173610607, lambda t: abs(t['m_Intensity'] - 225e6/130.6) < 1),
    ('P4-L1 uber VL L1', 8534810819182842105, lambda t: abs(t['baseIntensity'] - 6e7/130.6) < 1),
    ('P4-L1 uber VL R1', -3386041108330933819, lambda t: abs(t['baseIntensity'] - 6e7/130.6) < 1),
    ('P4-L1 uber VL L2', 2289543280056306335, lambda t: abs(t['baseIntensity'] - 6e7/130.6) < 1),
    ('P4-L1 uber VL R2', 6033101797241317980, lambda t: abs(t['baseIntensity'] - 6e7/130.6) < 1),
    ('P4-L1 uber VL C', -9088755674495672948, lambda t: abs(t['baseIntensity'] - 6e7/130.6) < 1),
    ('P4-L1 uber HD L1', 6791648643601924141, lambda t: abs(t['m_LightDimmer'] - 3.265) < 1e-4),
    ('P4-L1 uber HD R1', 5169925621574588565, lambda t: abs(t['m_LightDimmer'] - 3.265) < 1e-4),
    ('P4-L1 uber HD L2', -1567414056922839998, lambda t: abs(t['m_LightDimmer'] - 3.265) < 1e-4),
    ('P4-L1 uber HD R2', 7501772747951412645, lambda t: abs(t['m_LightDimmer'] - 3.265) < 1e-4),
    ('P4-L1 uber HD C', 3555624500610737366, lambda t: abs(t['m_LightDimmer'] - 3.265) < 1e-4),
    ('P4-N1 reg HD L', -7701516425423023808, lambda t: abs(t['m_LightDimmer'] - 0.025) < 1e-6),
    ('P4-N1 reg HD C', -6580456342852483037, lambda t: abs(t['m_LightDimmer'] - 0.025) < 1e-6),
    ('P4-N1 reg HD R', -6425873405772852231, lambda t: abs(t['m_LightDimmer'] - 0.025) < 1e-6),
    ('P4-N2 pilot gains', -2084668369288665548, lambda t: abs(t['pilotSpotlightDirectGain29'] - 1.04) < 1e-6 and abs(t['pilotUberSpotlightDirectGain29'] - 2.08) < 1e-6),
    ('P3-S2 storm _Alpha 1', -6628243403970353085, lambda t: floats(t, '_Alpha') == [1.0]),
    ('P4-L5 mask lift v2', -5648752287448648138, lambda t: abs(t['m_LocalPosition']['y'] + 0.1363558) < 1e-5),
    ('P5-B hole passes draw tripod', 8008599845390615752, lambda t: [r['data']['layerMask']['m_Bits'] for r in t['references']['RefIds']] == [0x4, 0x600000, 0x600000]),
    ('CR2 ground pieces flush (0.25 m below the authored top)', 849137144785255243, lambda t: abs(t['m_LocalPosition']['y'] + 0.1529764) < 1e-5),
    ('CR2 shaft walls flush', -5338539720444585155, lambda t: abs(t['m_LocalPosition']['y'] + 0.1529764) < 1e-5),
    ('N1 HeadMesh renderer scale 0.2 (was 100; 1.0 did not remove the brown cap on the 6000.7 build; 0.001 and 0.05 left no valid head cells, the rise crashed)', 7189446630386173905, lambda t: all(abs(t['m_LocalScale'][a] - 0.2) < 1e-6 for a in 'xyz')),
    ('Engine hum: Hips Engine source clip tripod_engine_close_loop (1), volume 0.6', 9036293573639774777, lambda t: t['m_Resource']['m_PathID'] == 1628362830989880045 and abs(t['m_Volume'] - 0.6) < 1e-6 and t['Loop'] and t['Mute']),
    ('Phase 1 rise timing: NewIdle events (Horn 6s, AIEnable 20s, RiseFinished+StartTimer 21s)', -7575912052476302901, lambda t: [(e['functionName'], round(e['time'], 3)) for e in t['m_Events']] == [('HeadIKOn', 0.0), ('Horn', 6.0), ('AIEnable', 20.0), ('RiseFinished', 21.0), ('StartTimer', 21.0)]),
    ('Phase 1 rise timing: controller Tripod idle state restored to donor speed 0.9', 242691819229954753, lambda t: [round(s['data']['m_Speed'], 3) for sm in t['m_Controller']['m_StateMachineArray'] for s in sm['data']['m_StateConstantArray'] if s['data']['m_NameID'] == 951016368] == [0.9]),
    ('Phase 1 rise hot-start Timer on TripodRisingAnimation (21 s -> ServerTriggerRiseHotStart)', _rise_timer_pid('hotstart'), lambda t: t['m_GameObject']['m_PathID'] == 1338187800991017944 and t['seconds'] == 21 and t['startAtRuntime'] == 0 and t['countMethod'] == 1 and t['onTimerEnd']['m_PersistentCalls']['m_Calls'][0]['m_Target']['m_PathID'] == -7847938041944315642 and t['onTimerEnd']['m_PersistentCalls']['m_Calls'][0]['m_MethodName'] == 'ServerTriggerRiseHotStart' and t['onTimerEnd']['m_PersistentCalls']['m_Calls'][0]['m_Mode'] == 5),
    ('Phase 1 rise hot-start Timer attached to TripodRisingAnimation GO', 1338187800991017944, lambda t: _rise_timer_pid('hotstart') in [c['component']['m_PathID'] for c in t['m_Component']]),
    ('Phase 1 rise hot-start Timer in preload table', 1, lambda t: _rise_timer_pid('hotstart') in [p['m_PathID'] for p in t['m_PreloadTable']]),
    ('PR5 probe bounds Body 1.049', -7737457825553594360, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.049) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Body.003 (1) 1.023', -3941841055235269290, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Body.003 (2) 1.023', -8225606094165843898, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Extension 1 1.023', 2048793418778143299, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Extension 2 1.023', 2399098081781199606, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Extension 3 1.023', 8513227247240535290, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds Extension 4 1.023', -6626084296349352676, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 1.023) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds ProbeHead (1) 0.047', 463005930202559652, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 0.047) < 1e-5 for a in 'xyz')),
    ('PR5 probe bounds ProbeHeadFix 0.054', 6110777673887875067, lambda t: bool(t['m_UpdateWhenOffscreen']) and t['m_AABB']['m_Center'] == {'x': 0.0, 'y': 0.0, 'z': 0.0} and all(abs(t['m_AABB']['m_Extent'][a] - 0.054) < 1e-5 for a in 'xyz')),
    ('N1 BodyMesh renderer scale 1 (was 100)', 484159112650975066, lambda t: [t['m_LocalScale'][a] for a in 'xyz'] == [1.0, 1.0, 1.0]),
    ('P12 Sinkhole root untouched (scale 2.2724 uniform)', -4928634838486288229, lambda t: all(abs(v - 2.27239990234375) < 1e-6 for v in t['m_LocalScale'].values())),
    ('CR1 rise hole x0.68 Ground_Mask (scale x/z 0.68, y 1)', -5648752287448648138, lambda t: all(abs(t['m_LocalScale'][a] - 0.68) < 1e-6 for a in 'xz') and t['m_LocalScale']['y'] == 1.0),
    ('CR1 rise hole x0.68 Middle chunks (scale x/z 0.68, y 1)', 849137144785255243, lambda t: all(abs(t['m_LocalScale'][a] - 0.68) < 1e-6 for a in 'xz') and t['m_LocalScale']['y'] == 1.0),
    ('CR1 rise hole x0.68 Sinkhole_Mesh_Sides (scale x/z 0.68, y 1)', -5338539720444585155, lambda t: all(abs(t['m_LocalScale'][a] - 0.68) < 1e-6 for a in 'xz') and t['m_LocalScale']['y'] == 1.0),
    ('N1 RagdollSetup/HeadMesh untouched', -5502453858635196046, lambda t: [t['m_LocalScale'][a] for a in 'xyz'] == [100.0, 100.0, 100.0]),
    ('P5-C Rising music stereo + distance', 2953550898714604329, lambda t: [k['value'] for k in t['panLevelCustomCurve']['m_Curve']] == [1.0] and [k['value'] for k in t['spreadCustomCurve']['m_Curve']] == [1.0] and not t['Spatialize'] and t['MaxDistance'] == 900.0 and t['rolloffMode'] == 2),
    ('WA3 Music GO on, no pilot-mute component', -7550899719202977543, lambda t: len(t['m_Component']) == 2 and t['m_IsActive']),
    ('WA3 Sinkhole.musics empty (the game no longer mutes it for pilots)', -7370255387005993108, lambda t: t['musics']['m_PathID'] == 0),
    ('WA3 Music out of RisingSequenceSync.sinkholeAudio', -9098826607847480909, lambda t: len(t['sinkholeAudio']) == 14 and 2953550898714604329 not in [x['m_PathID'] for x in t['sinkholeAudio']]),
    ('WA3 Music plays on awake', 2953550898714604329, lambda t: t['m_PlayOnAwake'] and t['m_Enabled'] and t['MaxDistance'] == 900.0 and not t['Mute']),
    ('WA3 Music under the Sinkhole object', -1678607661219851672, lambda t: t['m_Father']['m_PathID'] == -4928634838486288229),
    ('WA3 Sinkhole object lists Music', -4928634838486288229, lambda t: [c['m_PathID'] for c in t['m_Children']].count(-1678607661219851672) == 1),
    ('HO2/HO3 horn banks', -7847938041944315642, lambda t: t['NormalHorn'] == 1 and t['recallHorns'] == t['healthydistanthorns'] == t['healthyhorns'] and len(t['healthyhorns']) == 8 and len(t['damagedhorns']) == len(t['damageddistanthorns']) == 8
        and t['damagedhorns'] != t['healthyhorns'] and len(t['distanthorns']) == 9 and t['recallHornsClose'] == t['healthyhorns'] and not any(t[k] for k in ('recallOrderHorns', 'crowdSpottedHorns', 'battleHorns', 'answerHorns'))),
    ('HO4 loops checked while piloting (PlayerUI event)', _v5_pid('engine-keep-alive'), lambda t: t['m_GameObject']['m_PathID'] == -906925064658355380 and t['m_Enabled'] and [c['m_MethodName'] for k in ('OnEnabled', 'Repeater') for c in t[k]['m_PersistentCalls']['m_Calls']] == ['EnsureMovementAudioPlayingLocal'] * 2),
    ('HO4 PlayerUI lists the event', -906925064658355380, lambda t: _v5_pid('engine-keep-alive') in [c['component']['m_PathID'] for c in t['m_Component']]),
    ('Rise horn near and far on one clip', -7331443826777326356, lambda t: t['HornClose']['m_PathID'] == t['HornFar']['m_PathID'] == 7425352382302704557),
    ('Rise horn clip is hornyHorns', 7425352382302704557, lambda t: abs(t['m_Length'] - 13.9) < 0.2 and t['m_Name'] in ('05risehorn', 'horn_closeRng_healthy_1')),
    ('Rise: no toe points, pod stays centred', -7331443826777326356, lambda t: t['riseFrontToes29'] == []),
    ('Rising music starts with the ground (no lead silence)', 8682140904801167116, lambda t: abs(t['m_Length'] - 143.23) < 0.1),
    ('PR1 probe Body keeps its shadow', -7737457825553594360, lambda t: t['m_CastShadows'] == 1 and t['m_Enabled']),
    ('HO2 Uberpod horn event: the three horn sources tuned to 0.8', _v5_pid('uber-horn-event'), lambda t: t['m_Enabled'] == 1 and t['m_GameObject']['m_PathID'] == 3428292859290693967 and all(
        [(c['m_Target']['m_PathID'], c['m_MethodName'], c['m_Mode'], round(c['m_Arguments']['m_FloatArgument'], 3)) for c in t[k]['m_PersistentCalls']['m_Calls']]
        == [(p, 'set_pitch', 4, f) for p in (7102839170805325963, -7966745034851916917, -6487275203399463763)] for k, f in (('OnEnabled', 0.8), ('Repeater', 0.8), ('OnDisabled', 1.0)))
        and t['DelayedOnEnabled']['m_PersistentCalls']['m_Calls'][0]['m_MethodName'] == 'EnsureMovementAudioPlayingLocal'),
    ('HO2 Uberpod head lists the event', 3428292859290693967, lambda t: _v5_pid('uber-horn-event') in [c['component']['m_PathID'] for c in t['m_Component']] and not t['m_IsActive']),
    ('HO4 engine timer 23 s after RiseFinished', _v5_pid('engine-after-rise'), lambda t: t['seconds'] == 23 and t['startAtRuntime'] == 0 and [c['m_MethodName'] for c in t['onTimerEnd']['m_PersistentCalls']['m_Calls']] == ['EnsureMovementAudioPlayingLocal', 'set_volume']
        and abs(t['onTimerEnd']['m_PersistentCalls']['m_Calls'][1]['m_Arguments']['m_FloatArgument'] - 0.6) < 1e-6),
    ('HO4 rise animation object lists the timer', 1338187800991017944, lambda t: _v5_pid('engine-after-rise') in [c['component']['m_PathID'] for c in t['m_Component']]),
    ('TK1 heat-ray blasts hit military vehicles (130), death explosion unchanged', -3941246682695787874, lambda t: t['sparesFriendlyMilitary'] == 0 and _tk1_counts() == {0: 130, 1: 1}),
    ('PR3 probe acceleration 1.25 (door run-up)', -3633558116567147062, lambda t: t['acceleration'] == 1.25),
    ('PR1 probe Body mesh under the head bone', 5795712317114935082, lambda t: any(tree_go_name(c['m_PathID']) == 'Body' for c in t['m_Children'])),
    ('PR1 probe Body object exactly on the head bone', 8314395808139335497, lambda t: t['m_Father']['m_PathID'] == 5795712317114935082 and all(t['m_LocalPosition'][a] == 0 for a in 'xyz')),
    ('P5-B2 hole gate curve', -3130467568247269541, lambda t: [(c['attribute'], c['classID'], [k['value'] for k in c['curve']['m_Curve']]) for c in t['m_FloatCurves']] == [('m_Enabled', 114, [0.0, 1.0, 0.0])] and abs(t['m_FloatCurves'][0]['curve']['m_Curve'][1]['time'] - 0.45) < 1e-4),   # third key = P11 off at 150 s
    ('P5-B2 gate script = volume', -3130467568247269541, lambda t: t['m_FloatCurves'][0]['script']['m_PathID'] == 1232978354437531182),
    ('P5-B shaft no decals', -706839795053427367, lambda t: '_DISABLE_DECALS' in t['m_ValidKeywords'] and t['m_CustomRenderQueue'] == 2000 and floats(t, '_SupportDecals') == [0.0]),
    ('P5-B2 top no decals', -2812510402543123210, lambda t: '_DISABLE_DECALS' in t['m_ValidKeywords'] and t['m_CustomRenderQueue'] == 2000 and t['m_Shader']['m_PathID'] == -9131526356163373820),
    ('P5-B smoke rate', -5669306322392331023, lambda t: [x['m_Value'] for x in t['m_PropertySheet']['m_Float']['m_Array'] if x['m_Name'] == 'spawn rate'] == [4.5]),
    ('P5-B2 smoke low + flat', 8931049112274489021, lambda t: abs(t['m_LocalPosition']['y'] + 0.27) < 1e-5 and abs(t['m_LocalScale']['y'] - 0.052884) < 1e-5),
    ('P5-B2 rim smoke 3', -4928634838486288229, lambda t: 2238573450991527839 in [c['m_PathID'] for c in t['m_Children']] and -701267285605384751 not in [c['m_PathID'] for c in t['m_Children']]),
    ('P5-B2 rim smoke preload', 1, lambda t: -6068652983285215756 in [p['m_PathID'] for p in t['m_PreloadTable']]),
    ('P5-B2 dust loop cut', 1924146781811162486, lambda t: t['EmissionModule']['rateOverTime']['scalar'] == 20.0 and t['InitialModule']['maxNumParticles'] == 100),
    ('P5-B2 sandstorm cut', 8264692304315705706, lambda t: t['EmissionModule']['rateOverTime']['scalar'] == 150.0 and t['InitialModule']['maxNumParticles'] == 2000),
    ('P3-S4 sinkhole top asphalt', -2812510402543123210, lambda t: dict(t['m_SavedProperties']['m_TexEnvs'])['_BaseColorMap']['m_Texture']['m_PathID'] == 5530375433573220368),
    ('AUDIT-1 bolt light no shadow', -3794919846814203622, lambda t: t['m_Shadows']['m_Type'] == 0),
    ('P3-S3 burn decal on rig root', 3847216336248731213, lambda t: t['m_Father']['m_PathID'] == 8086738136762672994),
    ('P3-S3 burn decal timing', 6023590739771078878, lambda t: t['startDelay']['scalar'] == 76.0 and t['InitialModule']['startLifetime']['scalar'] == 104.0),
]
P5A_CHECKS = [(f'P5-A1 disc fade + centre switch {pid}', pid, lambda t: bool(t['ColorModule']['enabled']) and t['ColorModule']['gradient']['minMaxState'] == 1
               and t['ColorModule']['gradient']['maxGradient']['m_NumColorKeys'] >= 7 and t['InitialModule']['startLifetime']['scalar'] == 250.0
               and t['CustomDataModule']['vector0_1']['minMaxState'] == 1 and t['CustomDataModule']['vector0_1']['maxCurve']['m_Curve'][0]['value'] == 0.0)
              for pid in (5364778223046975490, 1248774364672144610, 6405851588536274732)
] + [(f'P5-A1 ring emission ramp {pid}', pid, lambda t: t['EmissionModule']['rateOverTime']['minMaxState'] == 1 and not t['looping'])
     for pid in (-3418991619028338300, -702929199751971267)
] + [(f'15 storm delay {pid}', pid, (lambda d: lambda t: t['startDelay']['scalar'] == d + 10.0)(d)) for pid, d in
     {5364778223046975490: 0.0, 1248774364672144610: 0.0, 6405851588536274732: 0.0, -3418991619028338300: 1.0, -702929199751971267: 0.0}.items()
] + [
    ('P5-A2 NewStorm raised and scaled', 6880061453160544053, lambda t: round(t['m_LocalPosition']['y'], 1) == 73.4 and round(t['m_LocalScale']['x'], 2) == 50.54),
    ('P5-A2 bolt Startpoint raised', 8910221434706028979, lambda t: round(t['Startpoint']['y'], 0) == 746.0),
    ('P5-A2 bolt Host raised', -7987672016452942984, lambda t: round(t['m_LocalPosition']['y'], 0) == 746.0),
    ('P5-A3 weather volume weight 1', -4487279253404721039, lambda t: t['weight'] == 1.0),
    ('P5-A3 overcast cloud layer', 8404938506515281123, lambda t: all((t[l]['opacityR']['m_Value'], t[l]['opacityA']['m_Value']) == (0.0, 1.0) for l in ('layerA', 'layerB'))),
    # ---- P11 (5 Dec 2026, test-n batch) ----
    ('P11 hole gate: off 0-4.5 s, on, off again at 150 s', -3130467568247269541, lambda t: [(round(k['time'], 3), k['value']) for k in t['m_FloatCurves'][0]['curve']['m_Curve']] == [(0.0, 0.0), (0.45, 1.0), (15.0, 0.0)] and t['m_FloatCurves'][0]['path'] == ''),
    ('P11 smoke emitters drop 3 km at 175 s, before the hole closes at 200 s (position curves)', -3130467568247269541, lambda t: len(t['m_PositionCurves']) == 282 and sorted(c['path'] for c in t['m_PositionCurves'] if c['path'].startswith('smoke')) == ['smoke', 'smoke (1)', 'smoke (2)', 'smoke (3)', 'smoke (4)', 'smoke rim 0', 'smoke rim 1', 'smoke rim 2']
        and all([round(k['time'], 3) for k in _p11_keys(c)] == [0.0, 17.499, 17.5]
                and _p11_keys(c)[0]['value'] == _p11_keys(c)[1]['value']
                and sum((_p11_keys(c)[2]['value'][a] - _p11_keys(c)[0]['value'][a]) ** 2 for a in 'xyz') > 2500.0
                for c in t['m_PositionCurves'] if c['path'].startswith('smoke'))),
    ('CR1/CR2 collapse from the centre out: no Middle curve, starts 0..3.5 s, upward jump small', -3130467568247269541, lambda t: not any(c['path'] == 'Middle' for c in t['m_PositionCurves']) and _cr2_ok(t)),
    ('P11 Sinkhole destroyed at 200 s (was 550)', 4147863179953254414, lambda t: t['time'] == 200.0),
    ('P11 Sinkhole_FX destroyed at 150 s (was 550)', -6540112717637794299, lambda t: t['time'] == 150.0),
] + ([
    ('P11/HO1 recall1 at 05close1 level (movie edition)', -5095958807380511965, lambda t: _p11_level_ok(-5095958807380511965)),
    ('P11/HO1 recall2 at 05close1 level (movie edition)', -4316190508232933374, lambda t: _p11_level_ok(-4316190508232933374)),
    ('HO3 05close2 level-matched (movie edition)', -8204749759935919874, lambda t: _ho3_close_ok(-8204749759935919874)),
    ('HO3 05close3 level-matched (movie edition)', -6510141658876996450, lambda t: _ho3_close_ok(-6510141658876996450)),
    ('HO3 05close4 level-matched (movie edition)', 954669750394470403, lambda t: _ho3_close_ok(954669750394470403)),
    ('HO3 05close5 level-matched (movie edition)', 8406896395525057191, lambda t: _ho3_close_ok(8406896395525057191)),
    ('HO3 05close6 level-matched (movie edition)', 4139994785874842969, lambda t: _ho3_close_ok(4139994785874842969)),
    ('HO3 05close7 level-matched (movie edition)', -6284859415981491693, lambda t: _ho3_close_ok(-6284859415981491693)),
    ('HO3 05close8 level-matched (movie edition)', -6414172787241695994, lambda t: _ho3_close_ok(-6414172787241695994)),
    ('rise horn = the 2005 donor clip (PCM sha1 ec4a1fe0a001; checked 5 Dec)', 1840338292820522878, lambda t: hashlib.sha1(_p11_pcm_bytes(1840338292820522878)).hexdigest()[:12] == 'ec4a1fe0a001'),
] if EDITION == 'movie' else []) + [
    ('GR2 Legacy2005Restoration.outdoorMaxRopeLength = 75.0', -441284599515626931, lambda t: abs(t['outdoorMaxRopeLength'] - 75.0) < 1e-4),
    ('GR2 PhysicsBasedAITentacle root scale = 0.51359 (1.20x)', 1167451728622326007, lambda t: all(abs(t['m_LocalScale'][a] - 0.513588) < 1e-4 for a in 'xyz')),
]
CHECKS = CHECKS + P5A_CHECKS + verify_p3a.RISE_CHECKS + verify_p3a.EDITION_CHECKS[EDITION]
bad = 0
ok_hdr = (env.file.version_engine == '6000.7.0f1')
print('OK  ' if ok_hdr else 'FAIL', f'U8 BundleFile version_engine = 6000.7.0f1 (got {env.file.version_engine})')
bad += not ok_hdr
for name, pid, fn in CHECKS:
    try: ok = bool(fn(objs[pid].read_typetree()))
    except Exception as e: ok = False; name += f' ({type(e).__name__}: {e})'
    print('OK  ' if ok else 'FAIL', name); bad += not ok
print('FAILED' if bad else 'ALL VALUES PRESENT', bad)
sys.exit(1 if bad else 0)
