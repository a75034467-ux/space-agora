<p align="center">
  <img src="docs/banner.png" alt="S.S. AGORA — 우주 정거장 아고라" width="100%">
</p>

<h1 align="center">우주 정거장 아고라 · S.S. AGORA</h1>

<p align="center">
  <b>별이 쏟아지는 정거장에서 모닥불을 피우고,<br>
  소크라테스·플라톤·니체와 6분 동안 진짜로 토론하는 픽셀 웹게임</b>
</p>

<p align="center">
  로그인 없음 · 설치 없음 · 결제 없음 — 링크만 누르면 바로 탑승합니다.
</p>

<h3 align="center">
  <a href="https://space-agora.onrender.com">▶ 지금 바로 플레이하기</a>
</h3>

<p align="center">
  <a href="https://space-agora.onrender.com"><img alt="Live" src="https://img.shields.io/badge/%E2%96%B6_LIVE-space--agora.onrender.com-ff6b4a?style=for-the-badge"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white">
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-3-003B57?style=flat-square&logo=sqlite&logoColor=white">
  <img alt="Vanilla JS" src="https://img.shields.io/badge/JS-Vanilla_Canvas-F7DF1E?style=flat-square&logo=javascript&logoColor=black">
</p>

> 무료 호스팅(Render)이라 15분쯤 아무도 들어오지 않으면 배가 잠듭니다.
> 첫 접속이 30초쯤 느리면 한 번만 새로고침해 주세요. 그 뒤로는 바로 뜹니다.

---

## 🖼 미리 보기

**정거장 로비** — 조이스틱으로 걸어서 BAY 01~06 중 한 척에 탑승

![정거장 로비](docs/lobby.png)

**모닥불 선실** — 6분 라운드, 스포트라이트 차례에 주장을 올리고 공감·반박으로 답하기

![모닥불 선실](docs/cabin.png)

## ✨ 핵심 특징 6가지

### 1. 🚀 2D 픽셀 우주 정거장
별과 행성이 내려다보이는 정거장 홀을 조이스틱(또는 방향키)으로 직접 걸어 다닙니다.
열려 있는 6개 BAY 중 한 곳에 올라타면 그 배의 선실로 순간이동합니다. 정거장 바닥과 캐릭터는
이미지 파일 대신 JavaScript Canvas에 도트 단위로 직접 그립니다 — 외부 CDN도, 무거운 엔진도 없습니다.

### 2. 🔥 모닥불 6분 순환 자유 토론 & 생각 연료
선실 한가운데 모닥불이 타오르고, 라운드마다 새 주제가 깔립니다. 한 라운드는 **6분(360초)**.
차례가 되면 스포트라이트가 나를 비추고 **주장**을 올리고, 다른 승무원은 **공감(👍)** 또는 **반박(⚡)** 으로 답합니다. 주장 +14 · 공감 +6 · 반박 +8씩 **생각 연료** 게이지가 차오릅니다.
주장·공감·반박에는 **횟수 제한이 없습니다** — 한 라운드에 몇 번이든 올릴 수 있고, 한 주장에 몇 번이든 답할 수 있습니다(도배 방지를 위한 3초 최소 간격만 있습니다).
6분이 지나면 **"한 번 더 논쟁할까?" 찬반 투표**(40초)가 열리고, AI 승무원들도 각자 표를 던집니다.
연료가 아직 적으면 "더 하자" 쪽으로, 게이지가 가득 차면 "충분히 나눴다" 쪽으로 기웁니다.
6분이 짧아서 말이 길어지면 자연스럽게 핵심만 남습니다.

### 3. 🏛 AI 철학자 소크라테스 · 플라톤 · 니체의 실시간 반응
세 명의 AI 승무원이 각자의 성격대로 끼어듭니다. 소크라테스는 전제를 되묻고, 플라톤은 개인사를 원칙으로
끌어올리고, 니체는 누구의 기준인지·무엇을 포기하는지 정면으로 묻습니다. 방금 올라온 주장에서
**핵심 구절과 근거를 그대로 인용**해(“‘감정이 없으니까’ — 그 근거에서 한 가지만 묻겠네”) 받아치고,
아까 다른 승무원이 한 말과 부딪히는 지점까지 짚습니다. 같은 문장을 돌려쓰지 않고, 주제를 벗어난 말은
주제로 되돌립니다. 배에 아무도 없으면 **⚡ AI랑 바로 체험** 버튼 한 번으로 AI 2명과 즉시 출항할 수 있습니다.

### 4. 🔗 `?room=코드` 초대 링크 & 👏 이모지 리액션
`https://space-agora.onrender.com/?room=ABC123` 처럼 방 코드가 붙은 링크를 그대로 공유하면,
친구는 정거장을 거치지 않고 바로 그 우주선에 탑승합니다(정원이 찼거나 방이 사라졌으면 안내 후 정거장으로).
선실에서는 👏 🔥 🤯 😂 🤔 중 하나를 누르면 모든 승무원 화면의 캐릭터 머리 위에 2.5초 동안 리액션이 떠오릅니다.

### 5. 🖼 항해 요약 PNG 결과 카드
항해가 끝나면 오늘 나눈 주장과 반박이 한 장의 **항해 요약**으로 정리됩니다. 텍스트로 복사하거나,
Canvas로 그린 **PNG 결과 카드**로 저장해 자랑할 수 있습니다(모바일은 공유 시트 우선).
6분 토론의 결과물이 손에 남습니다.

### 6. 🧭 항해 미션·보상 & 한 번에 시작하는 주제
주제를 고르는 차례에는 **추천 주제 3개**가 카드로 뜹니다. 하나만 누르면 6분이 바로 시작되니
호스트가 매번 주제를 짜내지 않아도 됩니다(직접 적는 길도 그대로). 라운드마다 **생각 연료 단계**가
불씨 25% → 모닥불 50% → 횃불 75% → **별빛 항로 100%**로 올라가고, 단계를 넘을 때마다 배 전체에 알림이 갑니다.
개인 미션 3개(🎤 주장 3개 · ⚡ 공감·반박 6개 · 🤖 AI 철학자와 주고받기)를 모두 채우면 **'모닥불 지킴이' 배지**.
항해가 끝나면 주장·답·라운드·도착을 점수로 환산해 **S~C 등급과 칭호**(별빛 항해사 · 성좌의 항해사 ·
모닥불 승무원 · 첫 항해자)를 매기고, 배지 5종과 함께 요약 카드에 남깁니다.

<details>
<summary><b>그 밖에 챙긴 것들</b></summary>

- 🛡 **안전장치** — 주장·답글 3초 쿨타임, 이모지 1.5초 쿨타임(넘으면 `429`), 한/영 비속어 마스킹, 방장만 다른 승무원 내보내기
- 🚀 **첫 방문 가이드** — 처음 온 사람에게 정거장에서 10초 조작 안내
- 🎭 **이름마다 다른 픽셀 캐릭터** — 이름에서 뽑은 머리색·피부 조합으로 2등신 도트 승무원이 만들어집니다
- 📱 **모바일 대응** — 세로 화면에서는 선실과 대화 패널이 위아래로 분리
- ✍️ **타이핑 중에도 또렷한 무대** — 주장을 쓰는 동안 다른 승무원이 주장을 올리면 시트 안 '지금 무대' 카드에 바로 뜨고(흐림 없음), 공감·반박을 그 자리에서 남길 수 있습니다. 쓰던 초안은 그대로 남습니다
- 🛰 **부드러운 이동 동기화** — 스냅샷의 서버 시각을 비교해 늦게 온 옛 위치를 버리고, 이동 속도로 목표를 예측해 다른 승무원 캐릭터가 뒤로 튕기지 않습니다

</details>

## 🕹 이렇게 즐겨요

1. **입장** — [space-agora.onrender.com](https://space-agora.onrender.com) 에 접속해 승무원 이름을 정합니다.
2. **탑승** — 정거장에서 BAY 하나를 골라 올라타거나, **⚡ AI랑 바로 체험**으로 바로 출항합니다.
3. **토론** — 모닥불 앞에서 주제가 나오면 스포트라이트 차례에 주장을 올리고, 남의 주장에는 공감이나 반박으로 답합니다. 6분이 지나면 "한 번 더 논쟁할까?" 투표.
4. **기록** — 항해가 끝나면 결과 카드를 PNG로 저장해 공유합니다.

## 🚀 실행 방법

```bash
git clone https://github.com/a75034467-ux/space-agora.git
cd space-agora

python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 개발용
PORT=5000 python app.py

# 배포와 같은 방식
PORT=5000 gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --threads 4
```

`http://localhost:5000/` → 닉네임 입력 → 정거장 입장. DB 파일은 첫 실행 때 자동으로 만들어집니다.

### 점검 스크립트

```bash
python tests/smoke_test.py                        # 임시 포트에 앱을 띄워 전 흐름을 HTTP로 점검
SERVER=gunicorn python tests/smoke_test.py        # 배포와 같은 gunicorn 명령으로 점검
TEST_PORT=5090 DATA_DIR=/tmp/agora-test python tests/smoke_test.py
python tests/mobile_view_test.py                  # 390×844 화면에서 긴 주제 줄바꿈·주장/공감 반복 점검(Playwright)
python tests/feedback2_test.py                    # 타이핑 중 새 주장·이동 롤백·항해 미션/등급·AI 정원 점검(Playwright)
python tests/dialog_quality_test.py               # AI 응답 품질 — 사람 말 인용·근거 받아치기·인물별 차이·반복 없음
python tests/live_dialog_probe.py                 # 실제 방에서 AI 응답을 눈으로 확인 (BASE_URL로 라이브도 가능)
```

두 명의 접속자가 로비 입장 → 방 생성 → 입장 → 출항 → 주제 정하기 → 주장/반박까지,
초대 링크 탑승·이모지 리액션·쿨타임·비속어 마스킹·방장 강퇴·AI 바로 체험을 함께 확인하고 서버를 내립니다.
주장·공감·반박에 횟수 제한이 없는지(한 라운드에 주장 5개, 한 주장에 답 4개)도 확인합니다.
`mobile_view_test.py`는 Playwright(Chromium)가 설치돼 있어야 하며, 스크린샷을 `reports/space-agora-mobile/`에 남깁니다.

## 🧱 기술 스택

| 층 | 선택 | 이유 |
| --- | --- | --- |
| 서버 | **Python 3 + Flask** | `/`는 `index.html` 한 장, 나머지는 `/api/*` JSON. 파일 하나로 끝나는 단순함 |
| 상태 | **SQLite** | 로비·방·주장·반응을 DB 파일 하나에. 무료 호스팅에서도 디스크 없이 동작 |
| 화면 | **Vanilla JS + Canvas** | 정거장·선실 픽셀을 런타임에 직접 그림. 프레임워크 0, 외부 CDN 0 |
| 서빙 | **Gunicorn** (workers 1 + threads 4) | SQLite 파일 잠금을 피하려고 워커는 하나, 스레드로 동시성 |
| 배포 | **Render** 블루프린트(`render.yaml`) | 저장소 연결만으로 Web Service 생성 |

## 📁 프로젝트 구조

```
space-agora/
├── app.py              # Flask 서버 — /api/* 와 픽셀 캐릭터·장면 데이터
├── index.html          # 화면 전체(HTML·CSS·JS 한 파일), Canvas 렌더링
├── requirements.txt    # flask, gunicorn
├── Procfile            # gunicorn 실행 명령
├── render.yaml         # Render 블루프린트
├── tests/smoke_test.py # 앱을 띄워 전 흐름을 HTTP로 점검
├── tests/dialog_quality_test.py # AI 맥락 대화 품질 점검(서버 없이)
├── tests/mobile_view_test.py # 390×844 모바일 화면 점검(Playwright)
└── docs/               # README용 배너·스크린샷
```

## 🔌 API 한눈에

| 메서드 | 경로 | 하는 일 |
| --- | --- | --- |
| `GET` | `/api/health` | 상태 확인 (`{ok, now, rooms}`) |
| `GET` | `/api/load` | 현재 정거장·내 방 상태 한 번에 받기 |
| `POST` | `/api/lobby/enter` · `/api/lobby/move` | 정거장 입장 · 캐릭터 이동 |
| `POST` | `/api/ships` · `/api/quick` | 방 만들기 · AI 2명과 바로 출항 |
| `POST` | `/api/board` · `/api/start` | 탑승 · 항해 시작 |
| `GET` | `/api/room` | 선실 상태 폴링 |
| `POST` | `/api/claim` · `/api/reply` · `/api/react` | 주장 · 공감/반박 · 이모지 리액션 |
| `POST` | `/api/emote` · `/api/kick` | 머리 위 리액션 · 방장 내보내기 |
| `POST` | `/api/pick` · `/api/vote` · `/api/end` | 주제 정하기 · 투표 · 항해 종료(요약) |

모든 요청은 `X-User` 헤더로 승무원을 구분합니다. 브라우저는 `localStorage`에 만든
`web_<uuid>` ID를 자동으로 실어 보내므로, 같은 브라우저면 새로고침해도 같은 승무원입니다.

## ⚙️ 환경변수

| 이름 | 기본값 | 설명 |
| --- | --- | --- |
| `PORT` | `5000` | `python app.py`로 띄울 때의 포트 |
| `DATA_DIR` | `/tmp/space-agora-data` | SQLite `agora.db`가 만들어질 폴더. 없으면 자동 생성 |

> Render 무료 티어는 앱 디렉터리가 읽기 전용이라 `DATA_DIR=/tmp/space-agora-data`를 씁니다.
> `/tmp`는 재배포·재시작 때 비워지므로 항해 기록은 임시로만 남습니다. 오래 보관하려면
> Render 디스크(유료)를 붙이고 `DATA_DIR`을 그 마운트 경로로 바꾸세요.

## ☕ 만든 사람

**대나무슬리퍼** ([@a75034467-ux](https://github.com/a75034467-ux)) 가 만들고 굴리는 사이드 프로젝트입니다.
버그 제보나 아이디어는 [Issues](https://github.com/a75034467-ux/space-agora/issues)로 남겨 주세요.

<p align="center">
  <a href="https://space-agora.onrender.com"><b>▶ 6분만 시간 내서, 별빛 아래서 토론하고 오세요</b></a>
</p>
