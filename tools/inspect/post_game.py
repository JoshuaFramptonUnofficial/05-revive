"""Merge Ghidra output (run_game.sh) into analysis/data/game-code/<Class>.c with names.
Usage: python -I tools/inspect/post_game.py targets.tsv ghidraOutDir [outDir=analysis/data/game-code] [--keep-noise]
- FUN_/func_0x/0x18... call targets -> Class.Method (from the metadata; '/*+N*/' = body shared by N other methods, the
  name is then only one of them: verify); four IL2CPP runtime helpers are named from their usage pattern (RT below).
- metadata-usage slots (xRam0000000018.../DAT_18...) -> _S("string literal") or TI_<Class> (the class pointer);
  `*(TI_X + 0x98) + off` (Il2CppClass.static_fields) gets the static field name.
- `param_N + off` and `*(param_N + a) + b` get instance-field names (static fields excluded: they share low offsets);
  a local assigned exactly once from a class-typed field/param gets that class's field names too.
- param_N -> this / real parameter names (hidden struct-return buffer accounted for).
- removes IL2CPP boilerplate (metadata-init prologue, class-init `+0xdc` checks) unless --keep-noise.
Always verify against tools/disfull.py: Ghidra ran with -noanalysis (no types), names on shared stubs can be wrong."""
import sys, os, re, glob, collections, datetime, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gamemeta as G

# IL2CPP runtime helpers (not in the metadata), named from how every call site uses them: metadata-slot init, cctor
# check (+0xdc), null/bounds throws, GC write barrier after reference stores, new object/array/box from a TI_ class,
# type test against a TI_ class, internal-call resolver. Addresses are per game build (currently 27173651, re-located
# 5 Dec 2026 from the previous build's table with tools/inspect/find_rt.py).
# 'il2cpp_slot' is the jmp-thunk entry of the same function as il2cpp_init_metadata (label kept for continuity).
RT = {
      0x1804aebf0: 'il2cpp_ThrowIndexOutOfRange', 0x1804aec00: 'il2cpp_ThrowNullReference',
      0x1804ad590: 'il2cpp_array_new', 0x1804ad440: 'il2cpp_box', 0x1804aecc0: 'il2cpp_class_init',
      0x1804ae690: 'il2cpp_init_metadata', 0x1804ad570: 'il2cpp_isinst', 0x1804aebb0: 'il2cpp_object_new',
      0x1804aebc0: 'il2cpp_raise_exception', 0x1804aec80: 'il2cpp_resolve_icall', 0x1804ae6b0: 'il2cpp_slot',
      0x1804ad470: 'il2cpp_wbarrier'}
# Staleness guard: each helper's opcode bytes with rel32 operands as ?? (find_rt.py prints the first bytes). A game
# update moves the runtime block; a mismatch would mislabel every helper call, so refuse instead.
RT_SIG = {
      0x1804aebf0: '4883ec28e8????????', 0x1804aec00: '4883ec28e8????????', 0x1804ad590: '8bd2e9????????cc',
      0x1804ad440: 'e9????????cccccc', 0x1804aecc0: 'e9????????cccccc', 0x1804ae690: '4883ec28e8????????',
      0x1804ad570: '40534883ec20488bda', 0x1804aebb0: 'e9????????cccccc', 0x1804aebc0: '48895c2408574883ec20',
      0x1804aec80: '40534883ec20488bd9', 0x1804ae6b0: 'e9????????cccccc', 0x1804ad470: 'e9????????cccccc'}

def check_rt(all_methods):
    bad = []
    for a, s in RT_SIG.items():
        m = bytes(0 if s[i:i + 2] == '??' else 255 for i in range(0, len(s), 2))
        want = bytes(x & y for x, y in zip(bytes.fromhex(s.replace('??', '00')), m))
        got = bytes(x & y for x, y in zip(G.pe[G.off(a):G.off(a) + len(m)], m))
        if got != want or a in all_methods: bad.append('%s@%x' % (RT[a], a))
    if bad:
        sys.exit('post_game: RT helper addresses do not fit this game build (%s): run tools/inspect/find_rt.py on the '
                 'previous dll copy and update RT/RT_SIG (tools/README.md)' % ', '.join(bad))

def cid(s): return re.sub(r'[^A-Za-z0-9_]', '_', s)


_tcache = {}
def tdefs_named(cls):
    if cls not in _tcache: _tcache[cls] = [t['i'] for t in G.types if cid(G.fullname(t['i'])) == cls]
    return _tcache[cls]
def fmap(kind, c):
    """offset -> (fieldName, classTdefOrNone) for kind 'i' (instance fields of tdef c) or 's' (static fields of class name c)."""
    if kind == 'i': return G.instance_fields(c)
    d = {}
    for i in tdefs_named(c):
        for n, o, st, ft in G.own_fields(i):
            if st and o not in d: d[o] = ('static ' + n, ft)
    return d
NUM = r'(0x[0-9a-f]+|\d+)(?![0-9a-fx])'
def annotate(lines, params):
    env = dict(params); out = []
    def rhs_type(e, env):
        e = e.strip()
        m = re.fullmatch(r'\*\(\w+ \*\)\(TI_(\w+) \+ 0x98\)', e)
        if m: return ('s', m.group(1))
        m = re.fullmatch(r'\*\(\w+ \*\)\((\w+) \+ %s\)' % NUM, e)
        if m and m.group(1) in env:
            x = fmap(*env[m.group(1)]).get(int(m.group(2), 0)); return ('i', x[1]) if x and x[1] is not None else None
        m = re.fullmatch(r'\*\(\w+ \*\)\(\*\(\w+ \*\)\(TI_(\w+) \+ 0x98\) \+ %s\)' % NUM, e)
        if m:
            x = fmap('s', m.group(1)).get(int(m.group(2), 0)); return ('i', x[1]) if x and x[1] is not None else None
        return None
    for ln in lines:
        if re.match(r'^\s*\w+:\s*$', ln): env = dict(params)
        raw = ln
        # base + off
        def f(m):
            v = m.group(1)
            if v.startswith('TI_'): return m.group(0)
            x = fmap(*env[v]).get(int(m.group(2), 0)) if v in env else None
            return m.group(0) + ('/*%s*/' % x[0] if x else '')
        # chain *(T *)(base + a) + b  (annotates b with the field type of a)
        def ch(m):
            v, a_, b_ = m.group(1), int(m.group(2), 0), int(m.group(3), 0)
            if v.startswith('TI_'): return m.group(0)
            x =fmap(*env[v]).get(a_) if v in env else None
            y = fmap('i', x[1]).get(b_) if x and x[1] is not None else None
            return m.group(0) + ('/*%s*/' % y[0] if y else '')
        ln = re.sub(r'\*\(\w+ \*\)\((\w+) \+ %s\) \+ %s()' % (NUM, NUM), ch, ln)
        def st(m):
            x = fmap('s', m.group(1)).get(int(m.group(2), 0)); return m.group(0) + ('/*%s*/' % x[0] if x else '')
        ln = re.sub(r'\*\(\w+ \*\)\(TI_(\w+) \+ 0x98\) \+ %s' % NUM, st, ln)
        ln = re.sub(r'(?<![\w.*])(\w+) \+ %s(?! \+ |/\*)' % NUM, f, ln)
        out.append(ln)
        for m in re.finditer(r'(?:^\s*|[(,;]\s*)(\w+) =([^;=]+?)(?:;|,|\)\s*[,)])', raw):
            v = m.group(1)
            if v in params: continue
            t = rhs_type(m.group(2), env)
            if t: env[v] = t
            else: env.pop(v, None)
    return out

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; keep = '--keep-noise' in sys.argv
    tsv, gdir = args[0], args[1]; outdir = args[2] if len(args) > 2 else 'analysis/data/game-code'
    T = {}; order = {}
    for n, l in enumerate(open(tsv, encoding='utf-8')):
        a, nm, fc, ti, mi = l.rstrip('\n').split('\t'); T[(int(a, 16), nm)] = (fc, int(ti), int(mi)); order[(int(a, 16), nm)] = n
    AM = G.all_methods()
    check_rt(AM)
    def mname(v):
        if v in RT: return RT[v]
        ns = AM.get(v)
        if not ns: return None
        emitted[cid(ns[0])] = v
        return cid(ns[0]) + ('/*+%d*/' % (len(ns) - 1) if len(ns) > 1 else '')
    slotcache = {}; emitted = {}
    def slot(v):
        if v not in slotcache:
            lab = G.slot_label(v)
            if lab and lab.startswith('class '): lab = 'TI_' + cid(lab[6:])
            elif lab and lab.startswith('method '): lab = 'MI_' + cid(lab[7:])
            elif lab: lab = '_S(%s)' % lab
            slotcache[v] = lab
        return slotcache[v]
    by = collections.defaultdict(list)
    files = sorted(glob.glob(os.path.join(gdir, '*.c')))
    for f in files:
        t = open(f, encoding='utf-8').read(); hd, body = t.split('\n', 1)
        a, nm = hd[3:].split(' ', 1); a = int(a, 16)
        if (a, nm) not in T: continue
        fc, ti, mi = T[(a, nm)]
        mn, static, prm, rt, hidden = G.signature(mi)
        body = re.sub(r'\bFUN_%x\b' % a, cid(nm), body, count=1)
        # call targets / constants
        def callsub(m):
            v = int(m.group(1), 16); n = mname(v)
            if n: return n
            s = slot(v); return m.group(0) + ('/*%s*/' % s if s else '')
        body = re.sub(r'\b(?:FUN_|func_0x0*|0x)(18[0-9a-f]{7})\b', callsub, body)
        def slotsub(m):
            s = slot(int(m.group(1), 16)); return s if s else m.group(0)
        body = re.sub(r'\b(?:[a-z]+Ram0000000|_?DAT_|PTR_DAT_)(18[0-9a-f]{7})\b', slotsub, body)
        def fsub(m):   # read-only constants: show the value read as float32
            try:
                v = struct.unpack_from('<f', G.pe, G.off(int(m.group(1), 16)))[0]
                return m.group(0) + ('/*%gf*/' % v if v == v and (v == 0 or 1e-6 < abs(v) < 1e9) else '')
            except Exception: return m.group(0)
        body = re.sub(r'\b_?(?:UNK|DAT)_(18[0-9a-f]{7})\b(?!/\*)', fsub, body)
        def icall(m):   # il2cpp_resolve_icall(&UNK_x): x is the C string "UnityEngine.Class::Method(args)"
            try:
                o = G.off(int(m.group(1), 16)); return '"%s"' % G.pe[o:G.pe.index(b'\0', o)].decode('ascii', 'replace')[:120]
            except Exception: return m.group(0)
        body = re.sub(r'(?<=il2cpp_resolve_icall\()&_?UNK_(18[0-9a-f]{7})(?:/\*[^*]*\*/)?', icall, body)
        # a shared body is named after its first owner; prefer an owner whose class is a TI_ class used nearby
        lines = body.split('\n')
        for k, ln in enumerate(lines):
            if '/*+' not in ln: continue
            near = set(re.findall(r'\bTI_(\w+)', '\n'.join(lines[max(0, k - 3):k + 1])))
            def pick(m):
                v = emitted.get(m.group(1))
                if v is None or not near: return m.group(0)
                for al in AM[v]:
                    if cid(re.sub(r'\.\.?c?ctor$|\.[^.]+$', '', al)) in near: return cid(al) + '/*+%s*/' % m.group(2)
                return m.group(0)
            lines[k] = re.sub(r'\b(\w+)/\*\+(\d+)\*/', pick, ln)
        body = '\n'.join(lines)
        # field names: line scan with a var -> (kind, class) map ('i' instance, 's' static block of the class).
        # Params keep their type; a local takes the type of what it was last assigned from (class-typed field or
        # TI_X static block); every other assignment, and every label (jump target), forgets it.
        pos = []
        if hidden: pos.append(('__ret', None))
        if not static: pos.append(('this', ti))
        pos += [(cid(p) if cid(p) not in ('this', 'int', 'char', 'float', 'double', 'long', 'short') else p + '_', c) for p, _, c in prm]
        params = {'param_%d' % (k + 1): ('i', c) for k, (p, c) in enumerate(pos) if c is not None}
        body = '\n'.join(annotate(body.split('\n'), params))
        # rename params
        for k, (p, c) in enumerate(pos):
            body = re.sub(r'\bparam_%d\b' % (k + 1), p, body)
        if not keep:
            body = re.sub(r'\n( *)if \(\w+ == \'\\0\'\) \{\n(?:\1  il2cpp_init_metadata\([^\n]*\);\n)+\1  \w+ = \'\\x01\';\n\1\}', '', body)
            body = re.sub(r'\n( *)if \(!\w+\) \{\n\1  if \(\*\(int \*\)\(TI_\w+ \+ 0xdc\) == 0\) \{\n\1    il2cpp_class_init\([^\n]*\);\n\1  \}\n\1  \w+ = true;\n\1\}', '', body)
            body = re.sub(r'\n( *)if \(\*\(int \*\)\(TI_\w+ \+ 0xdc\) == 0\) \{\n\1  il2cpp_class_init\([^\n]*\);\n\1\}', '', body)
            body = re.sub(r'\n( *)if \(\(!\w+\) && \(\*\(int \*\)\(TI_\w+ \+ 0xdc\) == 0\)\) \{\n\1  il2cpp_class_init\([^\n]*\);\n\1\}', '', body)
        sig = '%s %s(%s)%s' % (rt, nm, ', '.join('%s %s' % (t_, p) for p, t_, c in prm), ' static' if static else '')
        aliases = [x for x in AM.get(a, []) if x != nm]
        hdr = '// ==== %s  @0x%x%s\n' % (sig, a, ('  [body shared with %d other method(s), e.g. %s]' % (len(aliases), ', '.join(aliases[:3]))) if aliases else '')
        by[fc].append((order[(a, nm)], hdr + body.strip('\n') + '\n'))
    os.makedirs(outdir, exist_ok=True)
    head = ('// Ghidra decompile of the CURRENT game GameAssembly.dll (build %s), generated %s by tools/inspect/post_game.py.\n'
            '// Reading aid only: no auto-analysis/types; names from il2cpp v108 metadata; verify with tools/disfull.py.\n'
            '// param_N renamed; /*field*/ = instance field at that offset; TI_X = class pointer; _S("..") = string literal;\n'
            '// IL2CPP metadata-init and class-init (+0xdc) boilerplate removed.\n\n') % (G.L.steam_build(), datetime.date.today())
    tot = 0
    used = set()
    for fc, fs in sorted(by.items()):
        txt = head + '\n'.join(t for _, t in sorted(fs))
        fn = cid(fc)
        while fn.lower() in used: fn += '_2'   # NightVision vs Nightvision on a case-insensitive file system
        used.add(fn.lower())
        open(os.path.join(outdir, fn + '.c'), 'w', encoding='utf-8', newline='\n').write(txt); tot += len(txt)
    print(len(by), 'classes,', sum(len(v) for v in by.values()), 'functions,', tot // 1024, 'KB')

if __name__ == '__main__': main()
