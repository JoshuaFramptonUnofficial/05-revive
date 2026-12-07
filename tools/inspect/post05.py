"""Merge scratch/rea05/out05/*.c into analysis/data/05-code/<Class>.c, replacing call addresses (FUN_/0x18...) with names from names.tsv."""
import re,glob,collections,os,sys
sys.path.insert(0,'tools'); import il2cpp106 as L
FO=L.field_offsets()
N={}
for l in open('analysis/data/05-code/names.tsv',encoding='utf-8'):
    a,n=l.rstrip('\n').split('\t'); N[int(a,16)]=n
pat=re.compile(r'\b(?:FUN_|0x)(18[0-9a-f]{7})\b')
def sub(m):
    v=int(m.group(1),16); return N.get(v,m.group(0)).replace(' ','_') if v in N else m.group(0)
FP=re.compile(r'param_1 \+ (0x[0-9a-f]+|\d+)')
def fields(cls,t):
    fo=FO.get(cls.split('.')[0] if not cls.startswith('<') else '',{})
    def f(m):
        v=int(m.group(1),0); n=fo.get(v); return m.group(0)+('/*%s*/'%n if n else '')
    return FP.sub(f,t)
by=collections.defaultdict(list)
for f in sorted(glob.glob('scratch/rea05/out05/*.c')):
    t=open(f,encoding='utf-8').read(); hd=t.split('\n',1)[0]; name=hd.split(' ',2)[2]
    cls=name.rsplit('.',1)[0]; by[re.sub(r'[^A-Za-z0-9_.$-]','_',cls)].append(fields(cls,pat.sub(sub,t)))
os.makedirs('analysis/data/05-code',exist_ok=True)
for c,ts in by.items(): open('analysis/data/05-code/%s.c'%c,'w',encoding='utf-8').write('\n'.join(ts))
print(len(by),"classes")
