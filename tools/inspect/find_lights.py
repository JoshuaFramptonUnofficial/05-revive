"""Find Light objects in a bundle by path (lights investigation)."""
import sys, UnityPy, re
b = sys.argv[1]
env = UnityPy.load(b)
from collections import Counter
c = Counter(o.type.name for o in env.objects)
print(c.most_common(25))
pat = re.compile(r'head|light|beam|cone|spot|volum|lamp', re.I)
for o in env.objects:
    if o.type.name in ('GameObject','Material','Shader','Mesh'):
        try:
            n = o.read().m_Name if o.type.name!='GameObject' else o.read().m_Name
        except Exception as e:
            continue
        if pat.search(n): print(o.type.name, o.path_id, n)
