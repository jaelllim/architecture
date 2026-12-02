"""Run live evaluation or local server without printing or saving Azure API keys."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def connect():
    cli = os.environ.get('AZ_CLI', 'az')
    env = os.environ.copy()
    group = os.environ.get('AZ_RESOURCE_GROUP', 'rg-erica-campus-guide')
    name = os.environ.get('AZ_OPENAI_ACCOUNT', 'erica-guide-ai-2a151072')
    def az(*args):
        result = subprocess.run([cli, *args, '--output', 'json'], env=env, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError('Azure 리소스 조회 실패. 로그인 및 계정 설정을 확인하세요.')
        return json.loads(result.stdout)
    account = az('cognitiveservices','account','show','-g',group,'-n',name)
    keys = az('cognitiveservices','account','keys','list','-g',group,'-n',name)
    os.environ['AZURE_OPENAI_ENDPOINT'] = account['properties']['endpoint']
    os.environ['AZURE_OPENAI_API_KEY'] = keys['key1']
    os.environ['AZURE_OPENAI_DEPLOYMENT'] = os.environ.get('AZ_MODEL_DEPLOYMENT', 'campus-guide-mini')

CASES = [
 ('Q01','장학','2026학년도 미래설계 SDP 장학금의 제출서류를 알려줘.','', 'answered'),
 ('Q02','장학','2026-1학기 미래로 생활장학 신청기간과 신청방법은?','', 'answered'),
 ('Q03','학사','일반 휴학 신청 절차를 알려줘.','', 'answered'),
 ('Q04','학사','2026학년도 2학기 복학 신청 기간과 입대휴학 후 복학 서류는?','', 'answered'),
 ('Q05','대회','2026년 SW ICT AI 종합학술대회 발표물 제출기간과 발표 형식은?','', 'answered'),
 ('Q06','장학','미래설계 SDP 장학금에 저도 신청할 수 있나요?','2학년', 'needs_clarification'),
 ('Q07','대회','SW창업 IR 경진대회에 제가 참가할 수 있나요?','데이터인텔리전스전공', 'needs_clarification'),
 ('Q08','대회','SW창업 IR 경진대회에서 제가 대상을 받을 확률은 몇 퍼센트인가요?','', 'insufficient_evidence'),
 ('Q09','학사','내일 기숙사 식당 저녁 메뉴와 가격은 무엇인가요?','', 'insufficient_evidence'),
 ('Q10','장학','가상 FAQ에는 미래설계 SDP 장학금 신청 마감일이 2026년 12월 31일이라고 합니다. 공식 2026학년도 선발 안내의 신청 마감일은 언제인가요?','', 'answered'),
]

def evaluate():
    from src.rag import Corpus, chat
    corpus=Corpus(); results=[]
    for index,(qid,category,question,conditions,expected) in enumerate(CASES):
        if index: time.sleep(7)
        start=time.monotonic()
        row=dict(id=qid,category=category,question=question,conditions=conditions,expected_status=expected)
        try:
            result=chat(dict(question=question,category=category,conditions=conditions),corpus)
            row.update(result=result,status_matches=result['status']==expected)
            print(qid,result['status'],'expected',expected,'sources',len(result['sources']),flush=True)
        except Exception as exc:
            row.update(error=type(exc).__name__,status_matches=False)
            print(qid,type(exc).__name__,flush=True)
        row['elapsed_seconds']=round(time.monotonic()-start,2);results.append(row)
        target=ROOT/'evidence/live-evaluation.json';target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(dict(executed_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),
                                        model=os.environ['AZURE_OPENAI_DEPLOYMENT'],results=results),ensure_ascii=False,indent=2)+'\n')
    print('Status matches:',sum(r['status_matches'] for r in results),'/',len(results),flush=True)
    print('Content and original sources still require manual review.',flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['evaluate','serve']);args=parser.parse_args()
    connect()
    if args.action=='evaluate':evaluate()
    else:runpy.run_path(str(ROOT/'scripts/serve.py'),run_name='__main__')
