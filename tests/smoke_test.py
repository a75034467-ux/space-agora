"""space-agora-web 점검 스크립트.

실제 포트에 앱을 띄워 GET / · /api/health 와 두 승무원의 로비 입장 → 방 생성 →
입장 → 주제 정하기 → 주장/반박 흐름을 HTTP로 확인하고 서버를 내린다.
초대 링크 탑승, 이모지 리액션, 전송 쿨타임, 비속어 마스킹, 방장 강퇴,
AI랑 바로 체험 흐름까지 함께 점검한다. 주장·공감·반박에 횟수 제한이 없는지
(한 라운드에 주장 5개, 한 주장에 답 4개)도 함께 확인하고,
모바일 주제 바가 ... 로 잘리지 않는 CSS가 들어갔는지 정적으로 검사한다.

    python tests/smoke_test.py            # python app.py 로 기동
    SERVER=gunicorn python tests/smoke_test.py   # 배포와 같은 gunicorn으로 기동
    TEST_PORT=5090 DATA_DIR=/tmp/x python tests/smoke_test.py
"""
import json
import os
import re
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
# 말줄임표로 끝난 인용이 조사·의존명사만 남기고 끊기지 않았는지 보는 목록
EMPTY_TAILS = ("은", "는", "이", "가", "을", "를", "의", "에", "와", "과", "도",
               "만", "서", "로", "수", "것", "거", "줄", "때", "듯", "게", "지")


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
    for needle in ("<title>우주 정거장 아고라", 'property="og:title"', "agora_visitor_id", 'headers["X-User"]',
                   'id="btn-invite"', 'id="emote-bar"', 'id="btn-quick"', 'id="guide"',
                   "agora.guide_seen", "/?room=", "api/emote", "AI랑 바로 체험", "결과 카드 저장"):
        if needle not in html:
            failures.append("GET / 응답에 %r 없음" % needle)
    # 모바일 주제 바(제목·질문) 줄바꿈 CSS — ... 생략 금지
    for needle in (".rbar .mid .ti{display:block",
                   ".rbar .mid .q{display:block",
                   "@media (max-width:767px)",
                   ".rbar .mid{order:3;flex:1 1 100%;text-align:left}"):
        if needle not in html:
            failures.append("모바일 주제 바 CSS 누락: %r" % needle)
    if "#room-question{margin:1px 0 0;font-size:10.5px;line-height:1.45;color:#8fa4cc;" not in html:
        failures.append("#room-question 주제 바 규칙이 없음")
    for sel in ("#room-question{margin:1px 0 0", ".rbar .mid .ti{display:block", ".rbar .mid .q{display:block"):
        block = html.split(sel)[1].split("}")[0] if sel in html else ""
        if "white-space:normal" not in block:
            failures.append("%s 가 줄바꿈(white-space:normal)이 아님: %r" % (sel, block))
        if "ellipsis" in block or "nowrap" in block:
            failures.append("%s 가 아직 … 로 잘림: %r" % (sel, block))
    if "라운드마다 4개까지" in html:
        failures.append("주장 횟수 제한 안내 문구가 남아 있음")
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

    print("== AI 맥락 응답 — 사람 말을 실제로 인용하는가")
    time.sleep(3.2)          # 주장 쿨타임
    ai_body = "AI는 감정이 없으니까 사람이 그린 그림이랑 같다고 볼 수 없어. 결국 감동은 사람이 만든 거 아닐까?"
    _, pclaim, _ = call("POST", "/api/claim", ua, {"body": ai_body})
    ai_cid = (((pclaim or {}).get("stage") or {}).get("current") or {}).get("id")
    if not ai_cid:
        failures.append("맥락 응답용 주장 등록 실패: %s" % pclaim)
    ai_replies = []
    deadline = time.time() + 26
    while time.time() < deadline:
        _, pr, _ = call("GET", "/api/room", ua)
        cur_now = ((pr or {}).get("stage") or {}).get("current") or {}
        if cur_now.get("id") == ai_cid:
            ai_replies = [r for r in (cur_now.get("replies") or []) if r.get("is_ai")]
        if ai_replies:
            break
        time.sleep(1.0)
    print("  AI 답글 %d개: %s" % (len(ai_replies), [r.get("nickname") for r in ai_replies]))
    for r in ai_replies:
        print("   -", r.get("persona"), "/", r.get("kind"), ":", r.get("body"))
    if not ai_replies:
        failures.append("AI 승무원이 주장에 공감/반박을 달지 않음")
    else:
        quoted = False
        for r in ai_replies:
            for frag in re.findall(r"‘([^’]{2,})’", r.get("body") or ""):
                if frag.replace("…", "") and frag.replace("…", "") in ai_body:
                    quoted = True
        if not quoted:
            failures.append("AI 답글이 사람 발언을 인용하지 않음: %s" %
                            [r.get("body") for r in ai_replies])
        if len({r.get("body") for r in ai_replies}) != len(ai_replies):
            failures.append("같은 주장에 같은 AI 문장이 중복: %s" %
                            [r.get("body") for r in ai_replies])
        for r in ai_replies:
            for frag in re.findall(r"‘([^’]+)…’", r.get("body") or ""):
                if frag.split(" ")[-1] in EMPTY_TAILS:
                    failures.append("말줄임표가 어절 중간에서 끊김: %r" % frag)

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

    print("== 횟수 제한 없음 — 한 주장에 공감·반박 4번")
    if cur.get("id"):
        for i in range(3):
            time.sleep(3.2)
            _, pmore, _ = call("POST", "/api/reply", ua,
                               {"claim_id": cur["id"], "kind": "agree" if i % 2 else "disagree",
                                "body": "같은 주장에 %d번째로 다는 의견입니다." % (i + 2)})
            if not (pmore or {}).get("ok"):
                failures.append("한 주장에 %d번째 답이 막힘(횟수 제한): %s" % (i + 2, pmore))
        _, pa4, _ = call("GET", "/api/room", ua)
        same_claim = None
        for cl in [((pa4 or {}).get("stage") or {}).get("current") or {}] + \
                   list(((pa4 or {}).get("stage") or {}).get("timeline") or []):
            if cl.get("id") == cur["id"]:
                same_claim = cl
        reply_total = (same_claim or {}).get("reply_count") or 0
        print("  같은 주장에 달린 답(전체):", reply_total)
        if reply_total < 4:
            failures.append("한 주장에 답 4개가 쌓이지 않음: %s" % reply_total)

    print("== 횟수 제한 없음 — 한 라운드에 주장 5번")
    time.sleep(3.2)
    ok_claims = 0
    for i in range(5):
        if i:
            time.sleep(3.2)
        _, pfive, _ = call("POST", "/api/claim", ua, {"body": "연속 주장 %d번째 — 라운드 횟수 제한 확인." % (i + 1)})
        if (pfive or {}).get("ok"):
            ok_claims += 1
        else:
            failures.append("한 라운드에 %d번째 주장이 막힘(횟수 제한): %s" % (i + 1, pfive))
    print("  라운드 안에서 올린 주장:", ok_claims, "개(기대 5)")
    if ok_claims < 5:
        failures.append("주장 횟수 제한이 남아 있음: %d/5" % ok_claims)

    print("== 이모지 리액션 (다른 승무원 화면에 보이는지)")
    _, pem, _ = call("POST", "/api/emote", ua, {"emoji": "👏"})
    if not (pem or {}).get("emote"):
        failures.append("이모지 등록 실패: %s" % pem)
    time.sleep(0.2)
    _, pa_em, _ = call("GET", "/api/room", ub)
    seen = [e.get("emoji") for e in (pa_em or {}).get("emotes") or [] if e.get("user_id") == ua]
    print("  B가 본 A의 리액션:", seen)
    if "👏" not in seen:
        failures.append("다른 승무원 화면에 이모지가 보이지 않음: %s" % pa_em)
    call("POST", "/api/emote", ua, {"emoji": "🔥"}, expect=429)
    call("POST", "/api/emote", ua, {"emoji": "💩"}, expect=400)

    print("== 전송 쿨타임 (주장 3초)")
    time.sleep(3.2)
    _, pc1, _ = call("POST", "/api/claim", ua, {"body": "쿨타임 확인용 첫 주장입니다."})
    if not (pc1 or {}).get("ok"):
        failures.append("쿨타임 확인용 주장 실패: %s" % pc1)
    call("POST", "/api/claim", ua, {"body": "바로 다시 올리는 주장은 막혀야 합니다."}, expect=429)

    print("== 비속어 마스킹")
    time.sleep(3.2)
    _, pmask, _ = call("POST", "/api/claim", ua, {"body": "이건 씨발 테스트 문장이고 fuck 도 들어간다."})
    masked_body = ""
    if (pmask or {}).get("ok"):
        masked_body = ((pmask or {}).get("stage", {}).get("current") or {}).get("body", "")
    print("  마스킹 결과:", masked_body)
    if "씨발" in masked_body or "fuck" in masked_body.lower():
        failures.append("비속어가 마스킹되지 않음: %s" % masked_body)
    if "*" not in masked_body:
        failures.append("비속어 마스킹 흔적(*)이 없음: %s" % masked_body)

    print("== 방장 강퇴")
    call("POST", "/api/kick", ub, {"user_id": ua}, expect=403)  # 방장이 아닌 B
    _, pkick, _ = call("POST", "/api/kick", ua, {"user_id": ub})
    if not (pkick or {}).get("ok"):
        failures.append("방장 강퇴 실패: %s" % pkick)
    _, pb_after, _ = call("GET", "/api/room", ub)
    if not (pb_after or {}).get("kicked"):
        failures.append("강퇴된 승무원에게 kicked 안내가 없음: %s" % pb_after)
    if ((pb_after or {}).get("room")) is not None:
        failures.append("강퇴된 승무원에게 방이 남아 있음: %s" % pb_after)
    call("POST", "/api/board", ub, {"room_id": rid, "nickname": "테스트B"}, expect=403)
    remain = [c.get("nickname") for c in (pkick or {}).get("crew") or []]
    if "테스트B" in remain:
        failures.append("강퇴 후에도 승무원 목록에 남아 있음: %s" % remain)
    if not ((pkick or {}).get("room", {}).get("notice", {}) or {}).get("text"):
        failures.append("강퇴 안내(notice)가 없음: %s" % pkick)

    print("== 초대 링크 흐름 (로비를 거치지 않고 방 코드로 바로 탑승)")
    ud = "web_dddd-4444"
    _, pboard_d, _ = call("POST", "/api/board", ud, {"room_id": rid, "nickname": "초대D"})
    if not (pboard_d or {}).get("room"):
        failures.append("초대 코드로 바로 탑승 실패: %s" % pboard_d)
    else:
        print("  초대 탑승:", pboard_d["room"].get("code"), "| 방장:", pboard_d["room"].get("is_host"))
    call("POST", "/api/board", "web_eeee-5555", {"room_id": "NOPE0", "nickname": "없는방"}, expect=404)

    print("== AI랑 바로 체험 (방 생성 + AI 2명 + picking)")
    uq = "web_ffff-6666"
    _, pq, _ = call("POST", "/api/quick", uq, {"nickname": "체험F"})
    qroom = (pq or {}).get("room") or {}
    qcrew = (pq or {}).get("crew") or []
    print("  체험 방:", qroom.get("code"), "| 상태:", qroom.get("status"),
          "| 승무원:", [(c.get("nickname"), c.get("is_ai")) for c in qcrew])
    if qroom.get("status") != "picking":
        failures.append("바로 체험 상태가 picking이 아님: %s" % pq)
    if len([c for c in qcrew if c.get("is_ai")]) != 2:
        failures.append("바로 체험 AI 승무원이 2명이 아님: %s" % qcrew)
    if not ((pq or {}).get("pick") or {}).get("is_ai"):
        failures.append("바로 체험의 첫 주제가 AI 차례가 아님: %s" % pq)
    _, pq2, _ = call("POST", "/api/quick", uq, {"nickname": "체험F"})
    if ((pq2 or {}).get("room") or {}).get("code") != qroom.get("code"):
        failures.append("바로 체험을 두 번 눌러 방이 중복 생성됨: %s" % pq2)
    time.sleep(2.8)
    _, pq3, _ = call("GET", "/api/room", uq)
    qstatus = ((pq3 or {}).get("room") or {}).get("status")
    print("  2.8초 뒤 체험 방 상태:", qstatus, "| 주제:", ((pq3 or {}).get("room") or {}).get("topic", {}).get("title"))
    if qstatus != "debating":
        failures.append("AI가 주제를 골라 6분 이야기가 시작되지 않음: %s" % pq3)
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
