"""Offline reader for the CURRENT game build (IL2CPP metadata v112), game closed. Replaces il2cpp108/disfull/post_game there.
Source of names, addresses and field offsets: a Cpp2IL `diffable-cs` dump (tools/README.md, "Current game, metadata v112").
  python -I tools/inspect/game112.py index DUMP_DIR INDEX.json            parse the dump once (seconds)
  python -I tools/inspect/game112.py pick INDEX.json OUT.tsv 'Class:regex' ...   functions to decompile (nested classes included)
  python -I tools/inspect/game112.py post INDEX.json GHIDRA_OUT OUT_DIR   name calls and fields, one .c file per class
  python -I tools/inspect/game112.py fields INDEX.json Class [regex]      field table (inherited fields included)
Names on shared bodies are marked /*+N*/ (one of N+1 candidates). Fields: `this`, plus any `/*field*/` base of a known class."""
import sys, os, re, json, glob, collections
BASE = 0x180000000
TYPE = re.compile(r'^(\t*)(?:\[[^\]]*\] *)*(?:(?:public|private|protected|internal|sealed|static|abstract|readonly|ref|unsafe) )*(class|struct|interface|enum) ([^:{]+?)(?: : (.+))?$')
FIELD = re.compile(r'^\t+(.*?)([\w<>$|]+|<[^ ]*>\w*)(?: = .*)?; //Field offset: 0x([0-9A-Fa-f]+)')
METHOD = re.compile(r'^\t+(.*?)([^\s(]+)\((.*)\) \{ \}')
ADDR = re.compile(r'\[Address\(RVA = "0x([0-9A-F]+)".*?Length = "0x([0-9A-F]+)"')

def index(dump, out):
    methods, fields, bases = [], collections.defaultdict(list), {}
    for f in glob.glob(os.path.join(dump, '**', '*.cs'), recursive=True):
        asm = os.path.relpath(f, dump).replace('\\', '/').split('/')[0]
        if not (asm.startswith(('Assembly-CSharp', 'WotW', 'UnityEngine', 'Mirror')) or asm == 'mscorlib'): continue
        stack, addr = [], None
        for l in open(f, encoding='utf-8-sig'):
            l = l.rstrip('\r\n')
            m = ADDR.search(l)
            if m: addr = int(m[1], 16), int(m[2], 16); continue
            m = TYPE.match(l)
            if m:
                d = len(m[1]); stack = stack[:d] + [m[3].strip()]; c = '.'.join(stack)
                if m[4]: bases[c] = m[4].split(',')[0].strip()
                continue
            if not stack: continue
            d = len(l) - len(l.lstrip('\t'))
            c = '.'.join(stack[:max(1, d)])
            m = FIELD.match(l)
            if m:
                fields[c].append([m[2], int(m[3], 16), m[1].strip(), ' static ' in ' ' + m[1] or ' const ' in ' ' + m[1]]); continue
            m = METHOD.match(l)
            if m and addr: methods.append([addr[0], addr[1], c, m[2], m[3], m[1].strip()]); addr = None
    json.dump({'methods': methods, 'fields': fields, 'bases': bases}, open(out, 'w'))
    print(len(methods), 'methods', len(fields), 'classes with fields')

def ftab(ix, c, seen=0):
    d = {}
    b = ix['bases'].get(c)
    if b and seen < 12: d.update(ftab(ix, b, seen + 1))
    for n, o, t, st in ix['fields'].get(c, []):
        if not st: d[o] = (n, t.split()[-1] if t else '')
    return d

def pick(ix, out, specs):
    rows = {}
    for s in specs:
        c, _, r = s.partition(':'); r = re.compile(r or '.', re.I)
        for a, n, k, m, p, t in ix['methods']:
            if (k == c or k.startswith(c + '.')) and n > 8 and r.search(k[len(c):] + '.' + m): rows.setdefault(a, k + '.' + m)
    with open(out, 'w', newline='\n') as f:
        for a, n in sorted(rows.items()): f.write('%x\t%s\n' % (a + BASE, n))
    print(len(rows), 'functions')

def clean(t):
    """Drop IL2CPP boilerplate: metadata-init and class-init blocks, declarations, null-reference throws, warnings."""
    t = re.sub(r'/\* WARNING.*?\*/\n', '', t)
    t = re.sub(r"(?m)^( *)if \(cRam\w+ == '\\0'\) \{\n(?:.*\n)*?\1\}\n", '', t)
    t = re.sub(r'(?m)^( *)if \(\*\(int \*\)\(\w+ \+ 0xdc\) == 0\) \{\n(?:.*\n)*?\1\}\n', '', t)
    t = re.sub(r'(?m)^ +(?:undefined\d*|longlong|int|uint|char|float|double|code|bool|ulonglong|byte|short|ushort) +\**\w+(?: \[\d+\])*;\n', '', t)
    t = re.sub(r'(?m)^ *pcVar\d+ = \(code \*\)swi\(3\);\n *(?:\w+ = )?\(\*pcVar\d+\)\(\);\n', '', t)
    return re.sub(r'\n\s*\n', '\n', t)

def post(ix, src, dst):
    by = collections.defaultdict(list)
    for m in ix['methods']: by[m[0] + BASE].append(m)
    def nm(a):
        v = by.get(a)
        return None if not v else re.sub(r'\W', '_', v[0][2] + '_' + v[0][3]) + ('/*+%d*/' % (len(v) - 1) if len(v) > 1 else '')
    files = collections.defaultdict(list); tabs = {}
    for f in sorted(glob.glob(os.path.join(src, '*.c'))):
        a = int(os.path.basename(f).split('_')[0], 16); txt = open(f, encoding='utf-8', errors='replace').read()
        m = by[a][0]; cls = m[2]; static = ' static ' in ' ' + m[5] + ' '
        txt = re.sub(r'(?:FUN_|func_0x0*)([0-9a-f]{9})\b', lambda x: nm(int(x[1], 16)) or x[0], txt)
        params = [p.strip().split(' ')[-1] for p in m[4].split(',') if p.strip()]
        names = ([] if static else ['this']) + params
        for i, n in enumerate(names, 1): txt = re.sub(r'\bparam_%d\b' % i, n, txt)
        if not static:
            t = tabs.setdefault(cls, ftab(ix, cls))
            def fld(x):
                o = int(x[2], 16) if x[2].startswith('0x') else int(x[2]); v = t.get(o)
                return x[0] + ('/*%s*/' % v[0] if v else '')
            txt = re.sub(r'\b(this) \+ (0x[0-9a-f]+|\d+)\b', fld, txt)
            for o, (n, ty) in list(t.items()):   # one level through a class-typed field of this
                if ty in ix['fields'] and '/*%s*/)' % n in txt:
                    t2 = tabs.setdefault(ty, ftab(ix, ty))
                    txt = re.sub(r'(/\*%s\*/\) \+ )(0x[0-9a-f]+)' % re.escape(n), lambda x: x[0] + ('/*%s*/' % t2[int(x[2], 16)][0] if int(x[2], 16) in t2 else ''), txt)
        txt = clean(txt)
        files[cls.split('.')[0]].append('// ==== %s %s.%s(%s) @0x%x%s\n%s' % (m[5], cls, m[3], m[4], a, ' shared +%d' % (len(by[a]) - 1) if len(by[a]) > 1 else '', txt))
    os.makedirs(dst, exist_ok=True)
    for c, l in files.items(): open(os.path.join(dst, re.sub(r'\W', '_', c) + '.c'), 'w', encoding='utf-8', newline='\n').write('\n'.join(l))
    print({c: len(l) for c, l in files.items()})

if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'index': index(*sys.argv[2:4])
    else:
        ix = json.load(open(sys.argv[2]))
        if cmd == 'pick': pick(ix, sys.argv[3], sys.argv[4:])
        elif cmd == 'post': post(ix, *sys.argv[3:5])
        else:
            for o, (n, t) in sorted(ftab(ix, sys.argv[3]).items()):
                if len(sys.argv) < 5 or re.search(sys.argv[4], n, re.I): print('%#x %s %s' % (o, t, n))
