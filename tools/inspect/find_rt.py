"""Re-locate the IL2CPP runtime helpers that post_game.py names (its RT table) after a game update.
Usage: python -I tools/inspect/find_rt.py OLD_GameAssembly.dll        (run from the project root)
The helpers belong to the Unity runtime, which only changes with a Unity update, so their code is byte-identical
between game builds apart from rel32 / rip-relative operands. For every entry of post_game.RT (addresses of the
build they were established on): follow the helper's thunk/wrapper in the old dll, build a masked signature of the
code it reaches, find that code in the current dll, then find the thunk/wrapper that reaches it now.
Prints the new RT table for post_game.py, each helper's first bytes (for its staleness guard) and a hit count per
step (1 and 1 = unambiguous). Old dll copy: a copy of the previous build; run this before deleting it after an update)."""
import os, sys, re, struct, collections
_here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, _here); sys.path.insert(0, os.path.dirname(_here))
import capstone
from il2cpp108 import pe as NEW, sections, base as BASE, off as noff
from post_game import RT as OLD

md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64); md.detail = True

def load_old(path):
    b = open(path, 'rb').read(); peo = struct.unpack_from('<I', b, 0x3c)[0]
    n = struct.unpack_from('<H', b, peo + 6)[0]; opt = struct.unpack_from('<H', b, peo + 20)[0]
    ib = struct.unpack_from('<Q', b, peo + 48)[0]; st = peo + 24 + opt
    ss = []
    for i in range(n):
        h = st + 40 * i; vs, va, rs, ro = struct.unpack_from('<IIII', b, h + 8)
        ss.append((b[h:h + 8].rstrip(b'\0').decode(), vs, va, rs, ro))
    return b, ib, ss

def fo(ss, ib, a):
    r = a - ib
    for nm, vs, va, rs, ro in ss:
        if va <= r < va + max(vs, rs): return ro + (r - va)
    raise ValueError(hex(a))

def reloc(ins):
    return ins.mnemonic in ('call', 'jmp') or ins.mnemonic[0] == 'j' or 'rip' in ins.op_str

def mask(ins):
    bs = list(ins.bytes)   # a list, so masked operand bytes can be None
    if reloc(ins):
        rip = 'rip' in ins.op_str
        imm = ins.imm_size or 0 if ins.imm_offset is not None else 0
        k, n = (ins.disp_offset, ins.disp_size) if rip else (ins.imm_offset, ins.imm_size)
        if k is None or not n:   # capstone 5 leaves these unset on some encodings: derive them from the bytes
            n = 4 if rip or ins.mnemonic == 'call' or ins.size != 2 else 1
            k = ins.size - n - (imm if rip else 0)
            print('  (mask fallback: %s %s %s -> operand at %d, %d bytes)' % (ins.mnemonic, ins.op_str, ins.bytes.hex(), k, n))
        for i in range(k, k + n): bs[i] = None
    return b''.join(b'.' if x is None else re.escape(bytes([x])) for x in bs)

def sig(b, o, ntail=12):
    """masked byte regex of the function at file offset o: instructions up to and including the first relocatable
    one, then following instruction bytes until ntail bytes follow it."""
    rx = b''; tail = 0; hit = False
    for ins in md.disasm(b[o:o + 192], 0):
        rx += mask(ins)
        if hit:
            tail += ins.size
            if tail >= ntail or reloc(ins): break
        if reloc(ins): hit = True
    return rx

def follow(b, ss, ib, a):
    """(kind, target va) of the helper at a: 'thunk' = jmp rel32, 'wrap' = sub rsp,28 ; call rel32, else 'direct'."""
    f = b[fo(ss, ib, a):][:9]
    if f[0] == 0xe9: return 'thunk', a + 5 + struct.unpack_from('<i', f, 1)[0]
    if f[:5] == b'\x48\x83\xec\x28\xe8': return 'wrap', a + 9 + struct.unpack_from('<i', f, 5)[0]
    return 'direct', a

def main():
    old, ib, ss = load_old(sys.argv[1])
    _, tvs, tva, tsz, tro = [s for s in sections if s[0] == '.text'][0]
    text = NEW[tro:tro + tsz]
    def find_code(t_old):
        rx = sig(old, fo(ss, ib, t_old))
        return [tva + m.start() for m in re.finditer(rx, text, re.S)]
    def find_x(kind, t):
        if kind == 'direct': return [t]
        pat = b'\xe9(....)' if kind == 'thunk' else re.escape(b'\x48\x83\xec\x28\xe8') + b'(....)'
        out = []
        for m in re.finditer(pat, text, re.S):
            p = m.start(); rel = struct.unpack('<i', m.group(1))[0]; L = 5 if kind == 'thunk' else 9
            if tva + p + L + rel == t: out.append(tva + p)
        return out
    code = set(); new = {}; report = []
    for a, nm in sorted(OLD.items(), key=lambda x: x[1]):
        kind, t_old = follow(old, ss, ib, a)
        hits = find_code(t_old)
        t = hits[0] if len(hits) == 1 else None
        xs = find_x(kind, t) if t is not None else []
        new[nm] = BASE + xs[0] if len(xs) == 1 else None
        report.append([nm, kind, a, t_old, len(hits), len(xs), new[nm]])
    # The runtime block normally shifts by one constant between builds: take it from the unambiguous hits, apply it
    # to the rest and verify that the current dll holds the same code (relocated operands ignored) there.
    deltas = collections.Counter(n - a for (nm, kind, a, t_old, nh, nx, n) in report if n)
    delta = deltas.most_common(1)[0][0] if deltas else 0
    for r in report:
        if r[6]: continue
        cand = r[2] + delta
        if re.compile(sig(old, fo(ss, ib, r[2])), re.S).match(NEW, noff(cand)): r[6] = new[r[0]] = cand
    for nm, kind, a, t_old, nh, nx, n in report:
        fb = NEW[noff(n):noff(n) + 8].hex() if n else '-'
        tn = ''
        if n and kind != 'direct':
            _, t_new = follow(NEW, sections, BASE, n)
            tn = 'target %x (old body %x: %s the shift)' % (t_new, t_old, 'moved by' if t_new == t_old + delta else 'NOT')
        print('%-30s %-6s old %x -> new %s  [sig hits %d, thunk/wrapper hits %d]  first8 %s  %s' % (
            nm, kind, a, ('%x' % n) if n else 'NOT FOUND', nh, nx, fb, tn))
    print('\nRT = {' + ', '.join('0x%x: %r' % (v, k) for k, v in sorted(new.items()) if v) + '}')
    print('RT_MISSING =', sorted(k for k, v in new.items() if not v), ' shift', hex(delta))

if __name__ == '__main__': main()
