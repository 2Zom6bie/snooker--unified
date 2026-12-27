import sys, json, time
sys.path.insert(0,'.')
from ai_client import predict
t=time.time()
r=predict("Ronnie O'Sullivan", 'John Higgins', 'Northern Ireland Open', 'zh')
print('elapsed %.2fs'%(time.time()-t))
print('rate:', r['win_rate_a'], r['win_rate_b'], 'model', r['model'])
print('format:', r['format'])
print('weights:', r['weights'])
print('--- dims ---')
for d in r['dimensions']:
    print(' #%s %-10s w=%.2f rel=%+.3f favor=%s'%(d.get('rank'),d['key'],d['weight'],d['rel'],d['favor']))
    for m in d['metrics'][:4]:
        print('      %-16s A=%s B=%s'%(m['k'],m['a'],m['b']))
print('--- event ---'); print(json.dumps({k:v for k,v in r['event'].items() if k!='aRecord' and k!='bRecord'}, ensure_ascii=False)[:600])
print('aRecord:', r['event'].get('aRecord'), 'bRecord:', r['event'].get('bRecord'))
print('--- narrative zh ---'); print(r['narrative']['zh'])
print('--- narrative en ---'); print(r['narrative']['en'])
print('--- recent A ---'); print(json.dumps(r['recent']['a'][:2], ensure_ascii=False))
