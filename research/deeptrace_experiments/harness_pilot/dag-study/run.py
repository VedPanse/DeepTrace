"""Search bounded retrieval policies on authored DeepTrace snapshots."""
import ast
import json
import pathlib
import urllib.request

root = pathlib.Path(__file__).resolve().parent
cases = json.loads(next(pathlib.Path.home().glob('DSC-180A/DeepTrace/**/selector_evaluation/data/cases.json')).read_text())
dev = [x for x in cases if x['split'] == 'calibration']
test = [x for x in cases if x['split'] == 'test']

def retrieve(case, rule):
    files = case['history'][-1]['files']
    queue = [('runner.py', 0)]
    chosen = set()
    while queue:
        file, depth = queue.pop(0)
        if file in chosen:
            continue
        chosen.add(file)
        if depth >= rule['depth']:
            continue
        tree = ast.parse(files[file])
        calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                target = str(node.module) + '.py'
                if target in files and (rule['edge'] == 'import' or any((a.asname or a.name) in calls for a in node.names)):
                    queue.append((target, depth + 1))
    return chosen

def score(rows, rule):
    exact = count = 0
    for row in rows:
        selected = set(row['history'][-1]['files']) if rule == 'all' else retrieve(row, rule)
        s = row['selection']
        gold = {s['source_sidecar'][i]['file'] for i in s['current']['source_ids']}
        exact += selected == gold
        count += len(selected)
    return dict(exact=exact,total=len(rows),files=count)

seed = dict(edge='import',depth=1)
entry = dict(edge='import',depth=0)
cache = root/'proposal.json'
if not cache.exists():
    key = next(s.partition('=')[2].strip().strip('"').strip("'") for s in (root.parent/'.env').read_text().splitlines() if s.startswith('OPENROUTER_API_KEY='))
    prompt = f'Optimize file retrieval from a Python entrypoint. Seed follows local imports. Development exact-set score {score(dev,seed)}. Entrypoint alone scores {score(dev,entry)}. Some imports can be unused. Propose up to three rule configurations using edge = import or called (follow only imported symbols called by name), depth integer 0 to 2. Return JSON object with rules array. No other fields.'
    body = dict(model='openai/gpt-5.1',messages=[dict(role='user',content=prompt)],response_format=dict(type='json_object'),max_tokens=600)
    req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions',json.dumps(body).encode(),{'Authorization':'Bearer '+key,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=100) as response:
        raw=json.load(response)
    cache.write_text(json.dumps(dict(prompt=prompt,answer=json.loads(raw['choices'][0]['message']['content']),model=raw['model'],usage=raw['usage']),indent=2))
rules = json.loads(cache.read_text())['answer']['rules']
assert 0 < len(rules) <= 3 and all(r['edge'] in ('called','import') and r['depth'] in (0,1,2) for r in rules)
winner = max([seed]+rules,key=lambda r:(score(dev,r)['exact'],-score(dev,r)['files'],-r['depth']))
result = dict(winner=winner,development=[(r,score(dev,r)) for r in [seed]+rules],test={name:score(test,r) for name,r in [('all', 'all'),('entry',entry),('seed',seed),('winner',winner)]})
(root/'results.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result))
