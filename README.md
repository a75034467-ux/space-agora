# 우주 정거장 아고라 · 웹 (Render + Gunicorn)

피클 앱 밖 일반 웹 브라우저에서 돌아가는 독립 버전입니다. Flask 한 프로세스가
`index.html`(프론트 전체)과 `/api/*`를 함께 서빙하고, 상태는 SQLite 파일 하나에 담습니다.

## 구성

| 파일 | 설명 |
| --- | --- |
| `app.py` | Flask 서버. `GET /`가 `index.html`을 돌려주고, 나머지는 `/api/*` |
| `index.html` | 화면 전체(HTML·CSS·JS 한 파일). 외부 CDN을 쓰지 않습니다 |
| `requirements.txt` | `flask>=3.0`, `gunicorn>=21.2` |
| `Procfile` | `web: gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4` |
| `render.yaml` | Render 블루프린트(무료 Web Service, 싱가포르 리전) |
| `tests/smoke_test.py` | 임시 포트로 앱을 띄워 보는 점검 스크립트 |
| `.gitignore` | `__pycache__/`, `*.db`, `.env` 등 |

## 접속자 구분

피클 앱 안에서는 앱이 `X-User` 헤더를 넣어 주지만, 일반 브라우저에는 그런 것이 없습니다.
그래서 `index.html`이 브라우저마다 한 번 `localStorage["agora_visitor_id"]`에
`web_<uuid>` 형태의 ID를 만들어 두고, 모든 API 요청에 `X-User`로 실어 보냅니다.
브라우저 저장소를 지우면 새 승무원으로 인식됩니다.

## 공개 웹 기능 (최종판)

| 기능 | 설명 |
| --- | --- |
| 🔗 초대 링크 | `https://space-agora.onrender.com/?room=<ROOM_ID>` 를 복사해 공유. 링크로 들어와 이름을 정하면 정거장을 거치지 않고 바로 그 우주선에 탑승합니다(없거나 정원이 차면 안내 후 정거장). |
| 👏 이모지 리액션 | 선실에서 `👏 🔥 🤯 😂 🤔` 를 한 번 누르면 모든 승무원 화면의 캐릭터 머리 위에 2.5초간 떠오릅니다 (`POST /api/emote`). |
| 🖼 항해 요약 | 요약 화면에서 텍스트 복사와 Canvas로 그린 PNG 결과 카드 저장(모바일은 공유 시트 우선). |
| 🛡 안전장치 | 주장·답글 3초, 이모지 1.5초 쿨타임(`429`), 한/영 비속어 마스킹, 방장만 다른 승무원 내보내기(`POST /api/kick`). |
| ⚡ AI랑 바로 체험 | 정거장 HUD에서 한 번 누르면 방 생성 + AI 승무원 2명과 바로 `picking` 출항(`POST /api/quick`). |
| 🚀 첫 방문 가이드 | `localStorage["agora.guide_seen"]` 이 없으면 정거장에서 10초 조작 안내 배너를 보여줍니다. |

## 로컬 실행

```bash
cd space-agora-web
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 개발용
PORT=5000 python app.py

# 배포와 같은 방식
PORT=5000 gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4
```

`http://localhost:5000/` 접속 → 닉네임 입력 → 정거장 입장.

## 점검 (로컬 테스트)

```bash
python tests/smoke_test.py                      # python app.py 로 기동해 점검
SERVER=gunicorn python tests/smoke_test.py      # 배포와 같은 gunicorn 명령으로 점검
TEST_PORT=5090 DATA_DIR=/tmp/agora-test python tests/smoke_test.py
```

임시 포트에 앱을 띄워 `GET /` · `GET /api/health` 와, 서로 다른 접속자 두 명의
로비 입장 → 방 생성 → 입장 → 출항 → 주제 정하기 → 주장/반박 흐름을 HTTP로 확인하고
서버를 내립니다. 초대 링크 탑승, 이모지 리액션, 주장 쿨타임, 비속어 마스킹,
방장 강퇴, AI랑 바로 체험까지 함께 점검합니다. 테스트 DB는 `DATA_DIR`(기본 `/tmp`)에만 만들어집니다.

## 환경변수

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `PORT` | `5000` | `python app.py`로 띄울 때의 포트 |
| `DATA_DIR` | `/tmp/space-agora-data` | SQLite `agora.db`가 만들어질 폴더. 없으면 자동 생성 |

## Render 배포

1. 이 폴더를 GitHub 저장소에 올립니다. (다른 저장소의 하위 폴더로 둘 때는 Render에서
   **Root Directory** 를 `space-agora-web`으로 지정하고, `render.yaml`이 저장소 루트에서 보이도록
   두거나 수동 Web Service로 만드세요.)
2. Render 대시보드 → **New** → **Blueprint** 를 고르고 저장소를 연결하면 `render.yaml`대로
   서비스가 만들어집니다. (수동으로 만들 때는 **New → Web Service**, Runtime `Python`,
   Build `pip install -r requirements.txt`,
   Start `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4`.)
3. 첫 배포가 끝나면 `https://<서비스이름>.onrender.com` 에서 열립니다.

### 알아 둘 점

- **SQLite라서 workers 1 + threads 4**로 돌립니다. 여러 워커가 같은 파일에 쓰면 잠금 오류가 납니다.
- Render 무료 티어는 앱 디렉터리가 읽기 전용이라 `DATA_DIR=/tmp/space-agora-data`를 씁니다.
  `/tmp`는 재배포·재시작 때 비워지므로 항해 기록은 임시로만 남습니다. 오래 보관하려면
  Render 디스크(유료)를 붙이고 `DATA_DIR`을 그 마운트 경로로 바꾸세요.
- 무료 인스턴스는 15분간 요청이 없으면 잠들고, 다음 접속 때 다시 깨어납니다(첫 응답이 느립니다).
