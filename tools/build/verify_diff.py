import sys, UnityPy
a=UnityPy.load(sys.argv[1]); b=UnityPy.load(sys.argv[2])
da={o.path_id:(o.type.name,o.get_raw_data()) for o in a.objects}
db={o.path_id:(o.type.name,o.get_raw_data()) for o in b.objects}
print('objects',len(da),len(db),'missing',len(set(da)-set(db)),'extra',len(set(db)-set(da)))
d=[k for k in da if k in db and da[k][1]!=db[k][1]]
print('changed',len(d),[ (k,da[k][0]) for k in d])
