"""Old-vs-new diff of analysis/data/game-code with addresses, Ghidra variable names, declaration blocks and annotated
field offsets normalised, so that only statement-level code changes remain (a function that merely moved reads "same").
Usage (run from the project root with tools/venv/Scripts/python.exe -I):
  tools/inspect/cdiff.py                              table per class + every changed function; old = git HEAD
  tools/inspect/cdiff.py --old REV                    same with old = REV (the commit holding the previous build's C)
  tools/inspect/cdiff.py --old REV Class 'FuncRegex'   statement-level diff of the matching functions
Run the table form right after regenerating the C and before committing it (HEAD still holds the old C); afterwards
pass --old. "Changed" spans every game update between the two revisions. Written for the 27159880 re-check (5 Dec 2026)."""
import sys, re, subprocess, glob, os, collections, difflib
ADDR = re.compile(r'\b0x[0-9a-f]{6,}\b|_*[A-Z][A-Z_]*_[0-9a-f]{6,}\b|\b[a-zA-Z]+Ram0000000[0-9a-f]+|code_r0x[0-9a-f]+')
VAR = re.compile(r'\b(?:[a-zA-Z_]*Var\d+|local_[0-9a-f]+|[a-zA-Z_]*[Ss]tack[a-zA-Z_]*_[0-9a-f]+|in_[a-zA-Z0-9_]+)\b')
WARN = re.compile(r'/\*\s*WARNING[^\n]*?\*/\s*')
STATIC = re.compile(r'\+ (?:0x[0-9a-f]+|\d+)(/\*static )')
FIELD = re.compile(r'\+ (?:0x[0-9a-f]+|\d+)(/\*)')
DECL = re.compile(r'(?:[a-zA-Z_][a-zA-Z0-9_]*\s+)*[a-zA-Z_][a-zA-Z0-9_]*\s*\**\s*V(?:\s*\[\d+\])?(?:\s*=\s*\{[^}]*\})?\s*;\s*')
HDR = re.compile(r'// ==== (.*?)\s+@0x[0-9a-f]+')
def norm(s):
    s = STATIC.sub(r'+ S\1', WARN.sub('', s))      # warnings, addresses/symbols, Ghidra variable names, static offsets
    s = FIELD.sub(r'+ F\1', s)                      # instance-field offsets (classes gain fields; the name is what matters)
    return re.sub(r'\s+', ' ', VAR.sub('V', ADDR.sub('A', s))).strip()
def strip_decls(s):
    """keep only the statements: drop the signature and Ghidra's leading local declarations (their types and order
    follow the frame layout, not the logic)"""
    i = s.find('{ ')
    if i < 0: return s
    j = i + 2
    while True:
        m = DECL.match(s, j)
        if not m: break
        j = m.end()
    return s[j:]
def funcs(text):
    out = collections.OrderedDict(); name = None; buf = []
    for ln in text.split('\n'):
        if ln.startswith('// ==== '):
            if name: out[name] = '\n'.join(buf)
            m = HDR.match(ln); name = m.group(1) if m else ln; buf = []
        elif name is not None: buf.append(ln)
    if name: out[name] = '\n'.join(buf)
    return out
def stmts(s): return [x.strip() for x in re.split(r'(?<=[;{}])\s+', s) if x.strip()]
def load(cls, rev):
    old = subprocess.run(['git', '-c', 'safe.directory=*', 'show', '%s:analysis/data/game-code/%s.c' % (rev, cls)],
                         capture_output=True, text=True, encoding='utf-8')
    return funcs(old.stdout) if old.returncode == 0 else None
def table(rev):
    rows = []; detail = collections.defaultdict(list)
    for f in sorted(glob.glob('analysis/data/game-code/*.c')):
        cls = os.path.basename(f)[:-2]; nf = funcs(open(f, encoding='utf-8').read()); of = load(cls, rev)
        if of is None: rows.append((cls, None, len(nf), 0, 0, len(nf), 0)); continue
        same = changed = 0
        for n, b in nf.items():
            if n not in of: continue
            if strip_decls(norm(of[n])) == strip_decls(norm(b)): same += 1
            else: changed += 1; detail[cls].append(n)
        added = [n for n in nf if n not in of]; removed = [n for n in of if n not in nf]
        rows.append((cls, len(of), len(nf), same, changed, len(added), len(removed)))
    print('%-32s %5s %5s %5s %7s %5s %7s' % ('class', 'old', 'new', 'same', 'changed', 'added', 'removed'))
    for r in sorted(rows, key=lambda r: (-(r[4] + r[5] + r[6]), r[0])):
        print('%-32s %5s %5s %5s %7s %5s %7s' % tuple('-' if x is None else x for x in r))
    print('\nchanged functions:')
    for cls in sorted(detail, key=lambda c: -len(detail[c])): print('  %s: %s' % (cls, '; '.join(detail[cls])[:700]))
def statements(cls, pat, rev):
    of, nf = load(cls, rev), funcs(open('analysis/data/game-code/%s.c' % cls, encoding='utf-8').read())
    for n in nf:
        if not re.search(pat, n) or of is None or n not in of: continue
        a, b = stmts(strip_decls(norm(of[n]))), stmts(strip_decls(norm(nf[n])))
        ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != 'equal']
        print('== %s  statements old %d new %d, %d differing chunk(s)' % (n[:72], len(a), len(b), len(ops)))
        for tag, i1, i2, j1, j2 in ops[:4]:
            print('   OLD: ' + ' '.join(a[i1:i2])[:300]); print('   NEW: ' + ' '.join(b[j1:j2])[:300])
def main():
    args = sys.argv[1:]; rev = 'HEAD'
    if '--old' in args: k = args.index('--old'); rev = args[k + 1]; del args[k:k + 2]
    statements(args[0], args[1], rev) if args else table(rev)
if __name__ == '__main__': main()
