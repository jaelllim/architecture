"""Verify the live HTTPS UI and API; stores coursework evidence, never credentials."""
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
BASE='https://erica-campus-guide-2a151072.azurewebsites.net'
EVIDENCE=ROOT/'evidence';EVIDENCE.mkdir(exist_ok=True)

def call(path,payload=None):
    data=json.dumps(payload,ensure_ascii=False).encode() if payload is not None else None
    req=Request(BASE+path,data=data,headers={'Content-Type':'application/json'})
    with urlopen(req,timeout=60) as r: return r.status,r.read().decode()

results=[]
status,html=call('/')
assert status==200 and 'ERICA' in html and 'question-form' in html
results.append(dict(path='/',status=status,check='web page present'))
for path in ('/api/health','/api/documents'):
    status,raw=call(path);body=json.loads(raw)
    if path.endswith('documents'): assert len(body['documents'])==6
    else: assert body['ragEnabled'] and body['documentCount']==6
    results.append(dict(path=path,status=status,result=body))
for category,question,conditions,expected in [
 ('장학','2026학년도 미래설계 SDP 장학금 제출서류를 알려줘.','','answered'),
 ('장학','미래설계 SDP 장학금에 저도 신청할 수 있나요?','2학년','needs_clarification'),
 ('대회','SW창업 IR 경진대회에서 제가 대상을 받을 확률은 몇 퍼센트인가요?','','insufficient_evidence')]:
    time.sleep(7)
    status,raw=call('/api/chat',dict(question=question,category=category,conditions=conditions));body=json.loads(raw)
    assert body['status']==expected,(expected,body)
    results.append(dict(path='/api/chat',http_status=status,question=question,conditions=conditions,result=body))
    print(expected,'HTTP',status,'sources',len(body['sources']),flush=True)
    (EVIDENCE/'deployed-verification.json').write_text(json.dumps(dict(url=BASE,executed_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),results=results),ensure_ascii=False,indent=2)+'\n')
print('Live website, health, documents, answer, clarification and abstention verified.',flush=True)
state={'resource_group':'rg-erica-campus-guide','function_app':'erica-campus-guide-2a151072',
       'ai_resource':'erica-guide-ai-2a151072','storage_account':'ericaguide2a151072','url':BASE,
       'deployment':'campus-guide-mini','daily_request_limit':30,'monthly_request_limit':300}
(ROOT/'deployment-state.json').write_text(json.dumps(state,indent=2)+'\n')
