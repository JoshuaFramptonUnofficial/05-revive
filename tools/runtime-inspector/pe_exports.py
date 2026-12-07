"""Scratch: list the PE export directory of a DLL without pefile (read-only). Usage: pe_exports.py <dll> [name-filter]"""
import struct, sys
p = sys.argv[1]
flt = sys.argv[2] if len(sys.argv) > 2 else ''
b = open(p, 'rb').read()
u = lambda o: struct.unpack_from('<I', b, o)[0]
q = lambda o: struct.unpack_from('<Q', b, o)[0]
h = lambda o: struct.unpack_from('<H', b, o)[0]
nt = u(60); opt = nt + 24
nsec = h(nt + 6)
secs = []
for i in range(nsec):
    s = opt + h(nt + 20) + 40 * i
    secs.append((b[s:s + 8].rstrip(b'\0').decode(), *struct.unpack_from('<IIII', b, s + 8)))
def r2o(rva):
    for _, vs, rv, sz, raw in secs:
        if rv <= rva < rv + max(sz, vs):
            return raw + rva - rv
    raise ValueError(hex(rva))
exp_rva = u(opt + 112)          # PE32+: DataDirectory[0]
if not exp_rva:
    print('NO EXPORT TABLE'); sys.exit()
e = r2o(exp_rva)
nfun, nnam = u(e + 20), u(e + 24)
afun, anam, aord = r2o(u(e + 28)), r2o(u(e + 32)), r2o(u(e + 36))
dllname = b[r2o(u(e + 12)):].split(b'\0', 1)[0].decode()
names = []
for i in range(nnam):
    o = r2o(u(anam + 4 * i)); names.append(b[o:].split(b'\0', 1)[0].decode('ascii', 'replace'))
print(f'{dllname}: {nfun} functions, {nnam} names')
hits = [n for n in names if flt in n]
print(f'names containing "{flt}": {len(hits)}')
want = ['il2cpp_domain_get', 'il2cpp_domain_get_assemblies', 'il2cpp_thread_attach', 'il2cpp_thread_detach',
        'il2cpp_class_from_name', 'il2cpp_class_get_method_from_name', 'il2cpp_class_get_methods', 'il2cpp_class_get_fields',
        'il2cpp_class_get_type', 'il2cpp_type_get_object', 'il2cpp_runtime_invoke', 'il2cpp_object_new', 'il2cpp_class_init',
        'il2cpp_resolve_icall', 'il2cpp_string_new', 'il2cpp_string_chars', 'il2cpp_string_length', 'il2cpp_gchandle_new',
        'il2cpp_gchandle_free', 'il2cpp_array_length', 'il2cpp_array_get', 'il2cpp_array_object_data', 'il2cpp_method_get_name',
        'il2cpp_class_get_name', 'il2cpp_class_get_namespace', 'il2cpp_class_get_parent', 'il2cpp_class_get_field_from_name',
        'il2cpp_field_get_offset', 'il2cpp_field_static_get_value', 'il2cpp_field_get_value', 'il2cpp_object_get_class',
        'il2cpp_class_is_instantiable', 'il2cpp_class_get_image', 'il2cpp_image_get_class_count', 'il2cpp_image_get_class',
        'il2cpp_image_get_name', 'il2cpp_assembly_get_image', 'il2cpp_class_get_type', 'il2cpp_type_get_name',
        'il2cpp_object_unbox', 'il2cpp_value_box', 'il2cpp_gc_collect', 'il2cpp_is_vm_thread', 'il2cpp_current_thread_get',
        'il2cpp_monitor_enter', 'il2cpp_method_get_return_type', 'il2cpp_class_from_type', 'il2cpp_class_from_il2cpp_type',
        'il2cpp_type_get_class_or_element_class', 'il2cpp_defaults', 'il2cpp_attach_thread', 'il2cpp_set_commandline_arguments']
if flt == '':
    s = set(names)
    for w in want:
        print(('OK   ' if w in s else 'MISSING ') + w)
