"""Full-function disassembly (does not stop at the first ret; ends at the next known method start).
Usage: disfull.py Class.Method [Class.Method ...]   env OWN=ClassA,ClassB adds field labels. Run from project root with venv python -I."""
import sys, os, re, bisect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dis108 as d
from il2cpp108 import off
names=sorted(d.addr_name)
def full(a, own=None):
    i=bisect.bisect_right(names,a)
    end=names[i] if i<len(names) else a+0x4000
    code=d.pe[off(a):off(a)+(end-a)]
    out=[]
    for ins in d.md.disasm(code,a):
        s=f'{ins.address:x}: {ins.mnemonic} {ins.op_str}'
        m=re.search(r'0x([0-9a-f]+)$',ins.op_str)
        if ins.mnemonic in('call','jmp') and m and ins.mnemonic=='call': s+='   ; '+d.addr_name.get(int(m.group(1),16),'?')
        m=re.search(r'\[rip \+ 0x([0-9a-f]+)\]',ins.op_str)
        if m:
            t=ins.address+ins.size+int(m.group(1),16)
            try:
                import struct
                if 'xmm' in ins.op_str and ins.mnemonic.endswith('ss'): s+=f'   ; float {struct.unpack_from("<f",d.pe,off(t))[0]:g}'
                elif 'xmm' in ins.op_str and ins.mnemonic.endswith('sd'): s+=f'   ; double {struct.unpack_from("<d",d.pe,off(t))[0]:g}'
            except Exception: pass
        m=re.search(r'\[r\w+ \+ 0x([0-9a-f]+)\]',ins.op_str)
        if m and own:
            o=int(m.group(1),16); hits=[f'{tn}.{d.field_off[tn][o]}' for tn in own if o in d.field_off.get(tn,{})]
            if hits: s+='   ; '+' / '.join(hits)
        out.append(s)
    return out
if __name__=='__main__':
    own=os.environ.get('OWN','').split(',') if os.environ.get('OWN') else None
    for spec in sys.argv[1:]:
        for a,n in d.find(spec):
            print('====',spec,hex(a)); print('\n'.join(full(a,own)))
