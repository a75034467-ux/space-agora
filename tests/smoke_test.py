"""space-agora-web 점검 스크립트.

실제 포트에 앱을 띄워 GET / · /api/health 와 두 승무원의 로비 입장 → 방 생성 →
입장 → 주제 정하기 → 주장/반박 흐름을 HTTP로 확인하고 서버를 내린다.

    python tests/smoke_test.py            # python app.py 로 기동
    SERVER=gunicorn python tests/smoke_test.py   # 배포와 같은 gunicorn으로 기동
    TEST_PORT=5090 DATA_DIR=/tmp/x python tests/smoke_test.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("TEST_PORT", "5077"))
DATA_DIR = os.environ.get("DATA_DIR")  # None이면 앱 기본값(/tmp/space-agora-data)
BASE = "http://127.0.0.1:%d" % PORT

failures = []


def call(method, path, user=None, body=None, expect=200):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if user:
        req.add_header("X-User", user)
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            raw = res.read()
            status = res.status
    except urllib.error.HTTPError as err:
        raw = err.read()
        status = err.code
    try:
        payload = json.loads(raw.decode()) if raw else None
    except Exception:
        payload = None
    ok = status == expect
    print("  %s %-24s -> %s %s" % (method, path, status, "" if ok else "(expected %s)" % expect))
    if not ok:
        failures.append("%s %s: %s (expected %s) %s" % (method, path, status, expect, raw[:200]))
    return status, payload, raw


def raw_get(path):
    with urllib.request.urlopen(BASE + path, timeout=20) as res:
        return res.status, res.read().decode("utf-8", "replace")


def wait_health(tries=60):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as res:
                if res.status == 200:
                    return True
        except Exception:
            time.sleep(0.3)
    return False


env = dict(os.environ)
env["PORT"] = str(PORT)
env.pop("DATA_DIR", None)
if DATA_DIR:
    env["DATA_DIR"] = DATA_DIR

if os.environ.get("SERVER") == "gunicorn":
    cmd = [sys.executable, "-m", "gunicorn", "app:app", "--bind", "0.0.0.0:%d" % PORT,
           "--workers", "1", "--threads", "4"]
else:
    cmd = [sys.executable, "app.py"]
print("== 기동 (DATA_DIR=%s, cmd=%s)" % (DATA_DIR or "기본값", " ".join(cmd)))
proc = subprocess.Popen(cmd, cwd=PKG, env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    if not wait_health():
        print("서버가 뜨지 않았습니다.")
        sys.exit(1)

    print("== 정적 · 헬스")
    status, html = raw_get("/")
    print("  GET / -> %s, %d bytes" % (status, len(html)))
    if status != 200:
        failures.append("GET / status %s" % status)
    for needle in ("<title>우주 정거장 아고라", 'property="og:title"', "agora_visitor_id", 'headers["X-User"]'):
        if needle not in html:
            failures.append("GET / 응답에 %r 없음" % needle)
    status, payload, _ = call("GET", "/api/health")
    if not (payload or {}).get("ok"):
        failures.append("/api/health ok 아님: %s" % payload)

    print("== 두 승무원: 로비 입장 → 방 생성 → 입장")
    ua, ub = "web_aaaa-1111", "web_bbbb-2222"
    _, pa, _ = call("POST", "/api/lobby/enter", ua, {"nickname": "테스트A", "x": 700, "y": 1100})
    _, pb, _ = call("POST", "/api/lobby/enter", ub, {"nickname": "테스트B", "x": 800, "y": 1100})
    if "me" not in (pa or {}) or (pa or {}).get("me", {}).get("nickname") != "테스트A":
        failures.append("A 로비 입장 응답 이상: %s" % pa)
    # B가 들어온 뒤 A가 다시 폴링하면 B가 보여야 한다
    _, pa2, _ = call("POST", "/api/lobby/enter", ua, {"nickname": "테스트A", "x": 700, "y": 1100})
    others = (pa2 or {}).get("players") or []
    if not any(p.get("nickname") == "테스트B" for p in others):
        failures.append("A에게 B가 보이지 않음: %s" % others)

    _, ps, _ = call("POST", "/api/ships", ua, {"capacity": 4, "nickname": "테스트A"})
    ship = (ps or {}).get("ship") or {}
    rid = ship.get("id")
    print("  방 생성: %s (%s)" % (rid, ship.get("name")))
    if not rid:
        failures.append("방 생성 실패: %s" % ps)

    _, psh, _ = call("GET", "/api/ships", ub)
    if not any(s.get("id") == rid for s in (psh or {}).get("ships") or []):
        failures.append("B의 함선 목록에 방이 없음: %s" % psh)

    _, pboard, _ = call("POST", "/api/board", ub, {"room_id": rid, "nickname": "테스트B"})
    if not (pboard or {}).get("ok"):
        failures.append("B 입장 실패: %s" % pboard)

    print("== 출항(AI 승무원 태우기) → 주제 정하기")
    _, pstart, _ = call("POST", "/api/start", ua, {"with_ai": True})
    _, proom, _ = call("GET", "/api/room", ua)
    status_now = ((proom or {}).get("room") or {}).get("status")
    print("  출항 후 상태:", status_now, "| 승무원:", [(c["nickname"], c["is_ai"]) for c in (proom or {}).get("crew") or []])
    if status_now != "picking":
        failures.append("출항 후 상태가 picking이 아님: %s" % proom)

    picker = ((proom or {}).get("pick") or {}).get("user_id")
    picker_user = ua if picker == ua else ub
    _, ppick, _ = call("POST", "/api/pick", picker_user,
                       {"title": "웹 배포 첫 항해", "question": "일반 브라우저에서도 토론이 잘 굴러갈까요?"})
    _, proom2, _ = call("GET", "/api/room", ua)
    st2 = ((proom2 or {}).get("room") or {}).get("status")
    if st2 != "debating":
        failures.append("주제 정하기 후 상태가 debating이 아님: %s / %s" % (st2, ppick))

    print("== 주장 올리기(두 명)")
    _, c1, _ = call("POST", "/api/claim", ua, {"body": "A의 주장 — 브라우저에서도 토론은 충분히 가능하다."})
    _, c2, _ = call("POST", "/api/claim", ub, {"body": "B의 주장 — 몇 가지 아쉬움도 있다. 새로고침에 유의하자."})
    _, pa_room, _ = call("GET", "/api/room", ua)
    _, pb_room, _ = call("GET", "/api/room", ub)
    a_claims = (pa_room or {}).get("stage") or {}
    b_claims = (pb_room or {}).get("stage") or {}
    print("  A가 본 주장 수:", a_claims.get("count"), "| B가 본 주장 수:", b_claims.get("count"))
    if (a_claims.get("count") or 0) < 2 or (b_claims.get("count") or 0) < 2:
        failures.append("주장이 두 명에게 보이지 않음")
    mine_a = [c.get("mine") is not None for c in [a_claims.get("current") or {}]]
    if not any(c.get("is_me") for c in [a_claims.get("current") or {}, *(a_claims.get("timeline") or [])]):
        failures.append("A의 주장이 is_me로 표시되지 않음")

    print("== X-User 분리 확인")
    _, pc, _ = call("GET", "/api/room", "web_cccc-3333")
    if ((pc or {}).get("room")) is not None:
        failures.append("다른 접속자에게 남의 방이 보임: %s" % pc)

    print("== 공감/반박")
    cur = (b_claims.get("current") or {})
    if cur.get("id"):
        _, cid_room, _ = call("POST", "/api/reply", ua, {"claim_id": cur["id"], "kind": "disagree",
                                                         "body": "A의 반박 — 그래도 재미는 있다."})
        if not (cid_room or {}).get("ok"):
            failures.append("반박 등록 실패: %s" % cid_room)
    else:
        failures.append("현재 주장 없음 — 반박 테스트 불가")
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
    print("== 서버 종료")

print()
if failures:
    print("실패 %d건:" % len(failures))
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("모든 점검 통과")
