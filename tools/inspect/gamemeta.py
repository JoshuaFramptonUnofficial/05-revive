"""Shared helpers for pick_game.py / post_game.py (CURRENT game, il2cpp v108): nesting, every method VA (with shared-body
counts), instance-field tables per type (static fields excluded, inherited fields included), metadata-usage slot labels.
Built on tools/il2cpp108.py + dis108.py's name cache. Run from the project root."""
import sys, os, struct, bisect, collections, functools
sys.path.insert(0, 'tools'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import il2cpp108 as L
from il2cpp108 import meta, pe, u, q, h, off, name, types, METHODS, FIELDS, TYPES, img_of, module
GAME_IMAGES = {'Assembly-CSharp.dll', 'Assembly-CSharp-firstpass.dll', 'WotW.ModContracts.dll'}

# TypeDefinition (72 B): +8 byvalTypeIndex, +12 declaringTypeIndex (an Il2CppType index = byval of the declaring type),
# +16 parentIndex (Il2CppType index of the base class). Verified: <ScaleFix>d__77 +12 == UberPodSwitcher +8.
byval = [u(meta, TYPES + t['i'] * 72 + 8) for t in types]
tdef_of_type = {b: i for i, b in enumerate(byval)}
def decl(i):
    v = u(meta, TYPES + i * 72 + 12); return tdef_of_type.get(v) if v != 0xffffffff else None
def parent(i):
    v = u(meta, TYPES + i * 72 + 16); return tdef_of_type.get(v) if v != 0xffffffff else None
def top(i):
    while decl(i) is not None: i = decl(i)
    return i
def fullname(i):
    d = decl(i); return types[i]['name'] if d is None else fullname(d) + '.' + types[i]['name']

def methods(i):
    """[(methodName, va)] of type index i (va 0 = no body)."""
    t = types[i]
    if t['ms'] == 0xffffffff: return []
    arr = module(img_of.get(i, ''))
    out = []
    for idx in range(t['ms'], t['ms'] + t['mc']):
        p = METHODS + idx * 32; row = u(meta, p + 20) & 0xffffff
        out.append((name(u(meta, p)), arr[row - 1] if arr and row and row <= len(arr) else 0))
    return out

@functools.lru_cache(None)
def all_methods():
    """va -> [fullname.Method, ...] for every method body in the dll (several names = shared body, e.g. empty stubs)."""
    m = collections.defaultdict(list)
    for t in types:
        for n, a in methods(t['i']):
            if a: m[a].append(fullname(t['i']) + '.' + n)
    return m

def vnames():
    s = sorted(all_methods()); return s
def owner(a, _c={}):
    if 's' not in _c: _c['s'] = sorted(all_methods())
    s = _c['s']; k = bisect.bisect_right(s, a) - 1
    return (s[k], all_methods()[s[k]][0]) if k >= 0 else (0, '?')

# Field metadata (same registration lookup as fattr.py)
_pat = struct.pack('<Q', L.NT); _st = 0; _R = None
while True:
    _r = pe.find(_pat, _st)
    if _r < 0: break
    _st = _r + 1
    if q(pe, _r + 16) == L.NT:
        try: off(q(pe, _r + 8)); _R = _r; break
        except Exception: pass
TPTR = q(pe, _R - 8); FO = q(pe, _R + 8)
def il2type(ti):
    """(typeEnum, data, attrs) of Il2CppType index ti; data = typedef index for class(0x12)/valuetype(0x11)."""
    tp = q(pe, off(TPTR) + 8 * ti); bits = u(pe, off(tp) + 8)
    return (bits >> 16) & 0xff, q(pe, off(tp)), bits & 0xffff
@functools.lru_cache(None)
def own_fields(i):
    """[(name, offset, static, fieldTypeTdef or None)] declared by type i."""
    t = types[i]
    if t['fs'] == 0xffffffff or not t['fc']: return []
    ptr = q(pe, off(FO) + 8 * i)
    if not ptr: return []
    offs = struct.unpack_from('<%di' % t['fc'], pe, off(ptr)); out = []
    for k in range(t['fc']):
        p = FIELDS + (t['fs'] + k) * 12; ti = u(meta, p + 4)
        try: ty, data, attrs = il2type(ti)
        except Exception: ty, data, attrs = 0, 0, 0
        out.append((name(u(meta, p)), offs[k], bool(attrs & 0x10), data if ty in (0x12, 0x11) and data < L.NT else None))
    return out
@functools.lru_cache(None)
def instance_fields(i):
    """offset -> (name, fieldTypeTdef) for instance fields of i and its base classes (static fields excluded)."""
    d = {}; seen = set()
    while i is not None and i not in seen:
        seen.add(i)
        for n, o, st, ft in own_fields(i):
            if not st and o not in d: d[o] = (n, ft)
        i = parent(i)
    return d

# Metadata-usage slots ([rip+x] qwords initialised lazily at run time): file value (kind<<29)|(index<<1)|1.
# kind 4 = string literal (verified, litref.py); kind 1 = TypeInfo (Il2CppType index) -> class name; kind 2 = MethodDef
# index; kind 5 = generic method instance (index space not decoded: GetComponent<T>, List<T>.get_Item stay FUN_...).
import strlit
def slot_label(va):
    try: v = q(pe, off(va))
    except Exception: return None
    if not (v & 1) or v >= (1 << 32): return None
    kind, idx = (v >> 29) & 7, (v >> 1) & 0x0fffffff
    try:
        if kind == 4: return '"%s"' % strlit.lit(idx)[:100].replace('\n', '\\n').replace('*/', '*_/')
        if kind == 1:
            ty, data, _ = il2type(idx)
            if ty in (0x11, 0x12) and data < L.NT: return 'class ' + fullname(data)
            return 'class ' + TYPEN.get(ty, hex(ty))
        if kind == 2:   # MethodDef index (seen: MonoBehaviour.StartCoroutine as the thrower of its own exceptions)
            p = METHODS + idx * 32
            return 'method ' + fullname(h(meta, p + 4)) + '.' + name(u(meta, p))
    except Exception: return None
    return None

# Il2CppMetadataRegistration: fieldOffsetsCount, fieldOffsets, typeDefinitionsSizesCount, typeDefinitionsSizes, ...
SIZES = q(pe, _R + 24)
def instance_size(i):
    """Il2CppTypeDefinitionSizes.instance_size (value types include the 16-byte object header)."""
    try: return u(pe, off(q(pe, off(SIZES) + 8 * i)))
    except Exception: return None

# MethodDefinition (32 B, v108): +0 name, +4 declaringType (u16), +6 returnType (Il2CppType idx), +14 parameterStart,
# +20 token, +24 flags (0x10 = static), +30 parameterCount. ParameterDefinition (12 B): name, token, typeIndex.
from il2cpp108 import secs
def _param_table():
    t = next(t for t in types if t['name'] == 'UberPodSwitcher')
    for idx in range(t['ms'], t['ms'] + t['mc']):
        p = METHODS + idx * 32
        if name(u(meta, p)) == 'CollectRedLamps1118': ps = u(meta, p + 14)
    for o, s_, c in secs(12):
        try:
            if name(u(meta, o + ps * 12)) == 'roots': return o
        except Exception: pass
    raise RuntimeError('parameter table not found')
PARAMS = _param_table()
TYPEN = {1: 'void', 2: 'bool', 3: 'char', 4: 'sbyte', 5: 'byte', 6: 'short', 7: 'ushort', 8: 'int', 9: 'uint', 0xa: 'long',
         0xb: 'ulong', 0xc: 'float', 0xd: 'double', 0xe: 'string', 0x12: 'class', 0x11: 'struct', 0x14: 'array',
         0x15: 'generic', 0x1c: 'object', 0x1d: 'array', 0x13: 'T', 0x1e: 'T', 0x18: 'IntPtr', 0xf: 'ptr'}
def type_str(ti):
    try: ty, data, _ = il2type(ti)
    except Exception: return '?'
    if ty in (0x11, 0x12) and data < L.NT: return types[data]['name']
    return TYPEN.get(ty, hex(ty))
def signature(mi):
    """(name, static, [(pname, typeName, classTdefOrNone)], returnTypeName, hiddenReturnBuffer)"""
    p = METHODS + mi * 32; fl = h(meta, p + 24); ps = u(meta, p + 14); pc = h(meta, p + 30); rt = u(meta, p + 6)
    prm = []
    for k in range(pc if ps != 0xffffffff else 0):
        r = PARAMS + (ps + k) * 12; ti = u(meta, r + 8)
        try: ty, data, _ = il2type(ti)
        except Exception: ty, data = 0, 0
        prm.append((name(u(meta, r)), type_str(ti), data if ty == 0x12 and data < L.NT else None))
    hidden = False
    try:
        ty, data, _ = il2type(rt)
        if ty == 0x11 and data < L.NT:
            sz = instance_size(data); hidden = sz is not None and (sz - 16) not in (1, 2, 4, 8)
    except Exception: pass
    return name(u(meta, p)), bool(fl & 0x10), prm, type_str(rt), hidden
