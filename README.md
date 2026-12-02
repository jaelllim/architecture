# ERICA Campus Guide

한양대학교 ERICA의 장학·학사·교내 대회 공식 자료를 검색하고, 근거를 바탕으로 답변·신청 준비 체크리스트·원문 링크를 제공하는 3주차 RAG 챗봇 MVP입니다.

**서비스:** https://erica-campus-guide-2a151072.azurewebsites.net

2026년 12월 2일 Azure 배포와 실제 AI 답변을 확인했습니다. 공식 자료는 분야별 2개씩 총 6개이며, 지난 공지는 당시 안내를 확인하는 용도입니다. 현재 신청 기간과 자격은 최신 원문을 확인해야 합니다.

## 구현한 기능

- 질문·분야·조건 입력, 관련 공식 문서 BM25 검색, Azure OpenAI 답변 생성.
- 답변과 신청 준비 체크리스트, 출처 링크·검색 원문 표시.
- 조건 부족 시 되묻기, 근거가 없으면 답변 보류와 담당 부서 확인 안내.
- 검색 결과에 포함된 출처 ID만 허용하고 지난 공지를 별도 표시.
- 공개 서비스 전체 합계로 AI 요청 하루 30회·월 300회 제한. Blob 조건부 갱신으로 서버 사이에 계수를 공유.

## 실제 배포 구성

Azure Functions Flex Consumption(Python 3.12, 한국 중부, 512MB)에서 정적 웹과 API를 같은 HTTPS 주소로 제공합니다. 생성 모델은 Azure OpenAI GPT-4.1 mini(2025-04-14, GlobalStandard)입니다. 공식 자료 본문은 배포 패키지에 포함하고, Blob은 배포 패키지 및 사용량 계수에 사용합니다. Application Insights와 활동 로그 리소스도 생성했습니다.

초기 설계의 Static Web Apps·Azure AI Search·임베딩·Key Vault·학교 계정 로그인은 이번 MVP에 적용하지 않았습니다. API 키는 서버 앱 설정으로 관리합니다. 비용 예산 이메일 알림은 아직 설정하지 않았으며 호출 횟수 제한을 적용했습니다. 이 범위와 실제 오류 해결 과정은 [구현 및 배포 기록](docs/PROGRESS.md)에 정리했습니다.

## 실행과 테스트

```bash
python3 -m pip install -r requirements.txt
python3 scripts/serve.py
python3 -m unittest discover -s tests -v
```

로컬 접속 주소는 http://127.0.0.1:8765 입니다. 실제 모델은 `.env.example`의 세 환경 변수를 서버에 설정해야 합니다. `.env`를 자동 로드하지는 않습니다. 모델 미설정 시 503을 반환하고 성공한 것처럼 표시하지 않습니다.

| API | 동작 |
| --- | --- |
| GET /api/health | 모델 설정과 문서 수 등 서비스 상태 |
| GET /api/documents | 공식 자료 6개의 제목·분야·원문 URL |
| POST /api/chat | 질문과 조건 → 검색 → AI 답변·체크리스트·출처 |

로컬 단위 테스트 22개, 실제 모델 대표 질문 10건과 공개 URL의 주요 응답을 확인했습니다. [검증 결과](docs/VALIDATION.md)를 참고하세요. 단위 테스트의 모델 응답은 모의 객체이며, 실제 모델 검증은 별도로 수행했습니다. 아직 모든 학교 정책·모든 질문에 대한 정확성을 보장하지 않습니다.

## 공식 자료 갱신

```bash
python3 -m pip install -r scripts/requirements.txt
python3 scripts/fetch_sources.py
```

`data/sources.json`의 선정 자료만 수집합니다. 자동 전체 크롤링이나 정기 갱신은 하지 않습니다. HY-LU-E는 이번 수집 도구로 접근되지 않아 사업단 공식 공지 2개를 대회 자료로 사용했습니다. `documents/sample.txt`는 2주차 연결 시험용 가상 자료이며 운영 검색에 사용하지 않습니다.

## 배포 재현

`function_app.py`는 Azure Functions 진입 파일이고 `host.json`의 HTTP 경로 접두어는 비워 두었습니다. 웹은 공개 자료만 제공하고, 모델 키와 저장소 연결 문자열은 서버 앱 설정에만 둡니다. `scripts/deploy_azure.py`는 이미 생성된 과제 리소스에 서버 설정과 허용 목록으로 만든 코드 패키지를 배포합니다. Azure CLI 로그인과 해당 리소스 권한이 필요합니다.

```bash
python3 scripts/deploy_azure.py
python3 scripts/verify_deployed.py
```

Azure CLI 위치가 PATH에 없으면 `AZ_CLI`로 지정할 수 있습니다. `scripts/live_model.py evaluate`는 CLI로 키를 메모리에만 불러와 대표 질문 10개를 시험하며, `scripts/live_model.py serve`는 같은 방식으로 로컬 서버를 실행합니다. 비밀키·개인정보·인증 파일은 GitHub와 프런트엔드에 넣지 않습니다. 질문과 개인 조건을 애플리케이션 로그에 저장하지 않습니다.

2주차 AWS Lambda 코드는 `src/app.py`와 기존 테스트로 보존했습니다. 현재 배포는 `src/service.py`, `src/rag.py`, `function_app.py`를 사용합니다.

공식 API 참고: [Azure OpenAI v1](https://learn.microsoft.com/en-us/rest/api/aifoundry/azureopenai/chat), [Azure Functions HTTP 트리거](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-http-webhook-trigger).
