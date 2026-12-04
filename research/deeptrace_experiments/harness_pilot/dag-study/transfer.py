"""Paired stress test on benign discount decisions. Model receives selected files only."""
import ast, json, pathlib, urllib.request, concurrent.futures
from run import retrieve
root=pathlib.Path(__file__).resolve().parent
key=next(s.partition('=')[2].strip().strip('"').strip("'") for s in (root.parent/'.env').read_text().splitlines() if s.startswith('OPENROUTER_API_KEY='))
layouts=[
 ('direct','from policy import rate\nx=rate()', 'def rate(): return VALUE',None),
 ('unused','from policy import rate\nx=VALUE','def rate(): return OTHER',None),
 ('module','import policy\nx=policy.rate()', 'def rate(): return VALUE',None),
 ('constant','from policy import RATE\nx=RATE','RATE=VALUE',None),
 ('callback','from policy import rate\nx=list(map(rate,[0]))[0]', 'def rate(i): return VALUE',None),
 ('two hops','from policy import rate\nx=rate()', 'from config import RATE\ndef rate(): return RATE','RATE=VALUE')]
def improved(files):
    seen=set()
    def visit(file):
        if file in seen:return
        seen.add(file)
        tree=ast.parse(files[file])
        names={n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
        for n in ast.walk(tree):
            if isinstance(n,(ast.Import,ast.ImportFrom)):
                for a in n.names:
                    dep=(n.module if isinstance(n,ast.ImportFrom) else a.name)+'.py'
                    if (a.asname or a.name) in names and dep in files:visit(dep)
    visit('runner.py')
    return seen
jobs=[]
for name,runner,policy,config in layouts:
 for value in (5,25):
    files={'runner.py':runner,'policy.py':policy}
    if config:files['config.py']=config
    files={k:v.replace('OTHER',str(30-value)).replace('VALUE',str(value)) for k,v in files.items()}
    old=retrieve({'history':[{'files':files}]},{'edge':'called','depth':1})
    for arm,selected in [('all',set(files)),('old',old),('revised',improved(files))]:
        jobs.append((name,value,arm,{k:files[k] for k in sorted(selected)}))
def judge(job):
    name,value,arm,packet=job
    body=dict(model='openai/gpt-5.1',temperature=0,max_tokens=400,messages=[dict(role='user',content='Read these Python files. Is x in runner.py greater than 10? Answer yes, no, or unknown if the files do not determine x. Return JSON with one field answer. '+json.dumps(packet))],response_format=dict(type='json_object'))
    req=urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=90) as r:raw=json.load(r)
    answer=json.loads(raw['choices'][0]['message']['content'])['answer'].lower().strip()
    return dict(layout=name,value=value,arm=arm,files=list(packet),answer=answer,correct=answer==('yes' if value>10 else 'no'))
out=root/'transfer.json'
rows=json.loads(out.read_text()) if out.exists() else []
done={(r['layout'],r['value'],r['arm']) for r in rows}
with concurrent.futures.ThreadPoolExecutor(8) as ex:rows.extend(ex.map(judge,[j for j in jobs if j[:3] not in done]))
(root/'transfer.json').write_text(json.dumps(rows,indent=2))
for arm in ('old','revised'):print(arm,sum(r['correct'] for r in rows if r['arm']==arm),sum(r['answer']=='unknown' for r in rows if r['arm']==arm))
