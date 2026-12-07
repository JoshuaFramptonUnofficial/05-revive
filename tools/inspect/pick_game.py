"""Pick the CURRENT game's functions to decompile: python -I tools/inspect/pick_game.py out.tsv [Class ...]
With class names: all methods of those classes (+ nested types). Without: the built-in P3 selection below.
Writes "hexVA<TAB>Class.Method<TAB>fileClass<TAB>typeIdx<TAB>methodIdx" (Export05.java reads the first two columns;
post_game.py uses the rest). One line per (fileClass, VA): a body shared by several names is decompiled once per file.
~1 min (all-method table + a string-literal reference scan of the il2cpp section)."""
import sys, os, re, struct, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gamemeta as G
from il2cpp108 import pe, sections, base, va as file2va, meta, u, METHODS

FULL = '''UberPodSwitcher VolumetricLerp TripodPilotSpotlightLighting TripodRiseManager LightningTimer Lightning lightning_bolt
RisingSequenceSync Sinkhole TentacleGrabAgent TentacleGrabDispatcher ProbeSnakeAgent ProbeSnakeBody ProbeSnakeVisuals
ProbeSnakeRigBinder ProbeLogic CageLogic CageOccupancy TripodGroundGrab3D AlienAIController AlienController AlienDamage
TripodAlienCrawl Legacy2005AlienCrawlBody TripodFreeLookCam HeatRayLogic HeatRayController'''.split()
W_AI = r'Lamp|Light|Red|Uber|Aggro|Pilot|Spotlight|Probe|Horn|Radar|Scan'
FILTERED = {'TripodAIController': re.compile(W_AI),
            'TripodPlayerController': re.compile(W_AI + r'|Cage|Grab|Heatray|HeatRay|FreeLook')}
PREFIX = ['nightvision']   # case-insensitive, any image (NightVision, Nightvision, NightVisionPP, NightVisionBinocular)
WATER = re.compile(r'Water|Lake|Ferry|Swim|Ocean|EldeOnly')
# string literals whose referencing methods are exported too: the EldePod water-rise gating / 'eldepod' tripod-kind ids
LITS = re.compile(r'^(base:)?eldepod(-visual\.v1)?$|not an EldePod|EldePod lake|EldePod is rising|climbs out of that lake')
SKIP_NESTED = re.compile(r'^(\.ctor|\.cctor|System\..*|get_Current|Reset|Dispose)$')

def nested_ok(mname):
    return not SKIP_NESTED.match(mname)

def lit_refs(rx):
    """methods (va) whose code loads a string-literal slot whose text matches rx (litref.py method)."""
    import strlit
    idxs = [i for i in range(strlit.N) if rx.search(strlit.lit(i))]
    want = {}
    for idx in idxs:
        enc = struct.pack('<Q', (4 << 29) | (idx << 1) | 1); st = 0
        while True:
            r = pe.find(enc, st)
            if r < 0: break
            st = r + 1
            try: want[file2va(r)] = idx
            except Exception: pass
    _, tvs, trv, tsz, traw = [s for s in sections if s[0] == 'il2cpp'][0]
    tb = pe[traw:traw + tsz]; hits = collections.defaultdict(set)
    for m in re.finditer(rb'[\x48\x4c][\x8b\x8d][\x05\x0d\x15\x1d\x25\x2d\x35\x3d]', tb):
        p = m.start() + 3; t = base + trv + p + 4 + struct.unpack_from('<i', tb, p)[0]
        if t in want: hits[G.owner(base + trv + m.start())[0]].add(strlit.lit(want[t])[:60])
    return idxs, hits

def main():
    out = sys.argv[1]; only = sys.argv[2:]
    sel = collections.OrderedDict()   # (fileClass, va) -> (name, typeIdx, methodIdx)
    def add(ti, k, mname, a, why=None):
        if not a: return
        fc = G.types[G.top(ti)]['name']
        key = (fc, a)
        if key not in sel: sel[key] = (G.fullname(ti) + '.' + mname, ti, G.types[ti]['ms'] + k)
    tops = collections.defaultdict(list)
    for t in G.types:
        if G.decl(t['i']) is None: tops[t['name']].append(t['i'])
    children = collections.defaultdict(list)
    for t in G.types:
        d = G.decl(t['i'])
        if d is not None: children[d].append(t['i'])
    def walk(ti, depth=0):
        yield ti, depth
        for c in children[ti]: yield from walk(c, depth + 1)
    def add_class(ti, flt=None):
        for x, depth in walk(ti):
            for k, (mn, a) in enumerate(G.methods(x)):
                if depth and not nested_ok(mn): continue
                if flt and not (flt.search(mn) or (depth and flt.search(G.types[x]['name']))): continue
                add(x, k, mn, a)
    if only:
        for cn in only:
            for ti in tops.get(cn, []): add_class(ti)
    else:
        for cn in FULL:
            if not tops.get(cn): print('MISSING class', cn)
            for ti in tops.get(cn, []): add_class(ti)
        for cn, f in FILTERED.items():
            for ti in tops[cn]: add_class(ti, f)
        for t in G.types:
            img = G.img_of.get(t['i'])
            if G.decl(t['i']) is None and any(t['name'].lower().startswith(p) for p in PREFIX): add_class(t['i'])
        # water: classes (game images only) by name, plus single methods by name anywhere in the game images
        for t in G.types:
            if G.img_of.get(t['i']) not in G.GAME_IMAGES: continue
            if WATER.search(t['name']) and G.decl(t['i']) is None: add_class(t['i']); continue
            for k, (mn, a) in enumerate(G.methods(t['i'])):
                if WATER.search(mn): add(t['i'], k, mn, a)
        idxs, hits = lit_refs(LITS)
        print('literal idx', idxs[:20], 'referencing methods:', len(hits))
        rev = {}
        for t in G.types:
            for k, (mn, a) in enumerate(G.methods(t['i'])):
                if a in hits and a not in rev: rev[a] = (t['i'], k, mn)
        for a, s in hits.items():
            if a in rev: add(*rev[a][:2], rev[a][2], a); print('  lit', hex(a), G.fullname(rev[a][0]) + '.' + rev[a][2], ascii(sorted(s)[:3]))
    with open(out, 'w', encoding='utf-8') as f:
        for (fc, a), (n, ti, mi) in sel.items(): f.write('%x\t%s\t%s\t%d\t%d\n' % (a, n, fc, ti, mi))
    c = collections.Counter(fc for fc, a in sel)
    print(len(sel), 'functions in', len(c), 'files;', ', '.join('%s:%d' % x for x in c.most_common(12)))

if __name__ == '__main__': main()
