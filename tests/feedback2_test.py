"""2차 피드백 검증 — 타이핑 중 새 주장 읽기, 타인 이동 롤백, 항해 미션·보상, AI 정원.

로컬 서버(gunicorn 또는 python)를 띄우고 Playwright(Chromium)로 실제 화면을 확인한다.

  1) 주장 시트를 열고 타이핑하는 동안 다른 사람의 주장이 흐려지지 않고 또렷이 보이며
     '새 주장' 알림·공감/반박 버튼이 뜨는지(모바일 390×844)
  2) 그 알림에서 공감을 누르면 쓰던 주장 초안이 남은 채 답장 시트로 넘어가는지
  3) 다른 승무원이 움직일 때 내 화면의 그 캐릭터가 뒤로 튕기지(롤백) 않는지 — 프레임 단위 측정
  4) 항해 미션 카드(연료 단계·미션 3개·보상 문구)와 주제 추천·항해 등급이 화면에 뜨는지
     (모바일·데스크톱 레이아웃 포함)
  5) AI를 태우고 출항해도 다른 사람이 들어올 자리가 남는지(정원)

    python tests/feedback2_test.py [출력폴더]
    SERVER=gunicorn python tests/feedback2_test.py
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("FEEDBACK_TEST_PORT", "5096"))
DATA_DIR = "/tmp/space-agora-feedback2-test"
BASE = "http://127.0.0.1:%d" % PORT
HOST = "web_fb2-host-01"
GUEST = "web_fb2-guest-02"
MOVER = "web_fb2-guest-03"
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PKG, "..", "reports", "space-agora-feedback2")

failures = []
notes = []


def call(method, path, body=None, user=HOST, expect=200):
    req = urllib.request.Request(BASE + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    if user:
        req.add_header("X-User", user)
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.status, json.loads(res.read().decode() or "null")
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode() or "null")


def wait_health(tries=120):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as res:
                if res.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def start_server():
    env = dict(os.environ)
    env["PORT"] = str(PORT)
    env["DATA_DIR"] = DATA_DIR
    if os.environ.get("SERVER") == "gunicorn":
        cmd = [sys.executable, "-m", "gunicorn", "-w", "1", "--threads", "4",
               "-b", "127.0.0.1:%d" % PORT, "app:app"]   # Render와 같은 구성
    else:
        cmd = [sys.executable, "app.py"]
    return subprocess.Popen(cmd, cwd=PKG, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


FILTER_JS = """sel => {
  const el = document.querySelector(sel);
  if (!el) return null;
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  return {opacity: cs.opacity, filter: cs.filter, backdrop: cs.backdropFilter || cs.webkitBackdropFilter,
          visibility: cs.visibility, cls: el.className,
          top: Math.round(r.top), bottom: Math.round(r.bottom), left: Math.round(r.left),
          right: Math.round(r.right), h: Math.round(r.height),
          vw: innerWidth, vh: innerHeight};
}"""


def main():
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)
    proc = start_server()
    try:
        if not wait_health():
            print("서버가 뜨지 않았습니다:")
            print(proc.stdout.read()[-2000:] if proc.stdout else "")
            return 1

        # ---------------------------------------------------------------- 방 준비
        call("POST", "/api/lobby/enter", {"nickname": "대장", "x": 700, "y": 1100}, user=HOST)
        _, ps = call("POST", "/api/ships", {"capacity": 4, "nickname": "대장"}, user=HOST)
        ship = (ps or {}).get("ship") or {}
        code = ship.get("id") or ship.get("code")
        if not code:
            print("방 생성 실패:", ps)
            return 1
        for uid, nick in ((GUEST, "관찰자"), (MOVER, "이동하는사람")):
            call("POST", "/api/lobby/enter", {"nickname": nick, "x": 500, "y": 1100}, user=uid)
            st, board = call("POST", "/api/board", {"room_id": code, "nickname": nick}, user=uid)
            if st != 200:
                print("입장 실패:", uid, st, board)
                return 1
        print("방:", code, "| 승무원 3명 입장 완료")

        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()

            def make_ctx(uid, nick, vp):
                ctx = browser.new_context(viewport=vp, device_scale_factor=2,
                                          is_mobile=vp["width"] < 500, has_touch=vp["width"] < 500,
                                          locale="ko-KR")
                ctx.add_init_script(
                    "try{localStorage.setItem('agora_visitor_id','%s');"
                    "localStorage.setItem('agora.nick','%s');"
                    "localStorage.setItem('agora.guide_seen','1');}catch(e){}"
                    "window.__toasts=[];"
                    "document.addEventListener('DOMContentLoaded',function(){"
                    "  setInterval(function(){"
                    "    var t=document.getElementById('toast');"
                    "    if(!t) return;"
                    "    var txt=(t.textContent||'').trim();"
                    "    if(txt && !t.classList.contains('hidden') && window.__toasts[window.__toasts.length-1]!==txt)"
                    "      window.__toasts.push(txt);"
                    "  },120);});" % (uid, nick))
                return ctx

            def enter(ctx, diag=False):
                page = ctx.new_page()
                page.goto("%s/?room=%s%s" % (BASE, code, "&diag=1" if diag else ""), wait_until="load")
                page.wait_for_selector("#gate-enter", timeout=15000)
                page.click("#gate-enter")
                page.wait_for_selector("#room:not(.hidden)", timeout=20000)
                page.wait_for_timeout(2200)
                return page

            # =========================================================== (c) 주제 추천 + 미션 카드
            ctx_host = make_ctx(HOST, "대장", {"width": 390, "height": 844})
            host = enter(ctx_host)
            host.screenshot(path=os.path.join(OUT, "01-host-waiting.png"))
            host.click("#btn-start")
            host.wait_for_selector("#pick-custom:not(.hidden)", timeout=15000)
            host.wait_for_timeout(800)
            n_sug = host.evaluate("() => document.querySelectorAll('#pick-suggest button').length")
            print("\n== 주제 추천 버튼:", n_sug, "개")
            if n_sug < 2:
                failures.append("주제 추천 버튼이 %d개만 뜸" % n_sug)
            sug_box = host.evaluate(FILTER_JS, "#pick-suggest")
            print("   추천 영역:", json.dumps(sug_box, ensure_ascii=False))
            if sug_box and (sug_box["bottom"] > sug_box["vh"] + 2):
                notes.append("추천 영역이 화면 아래로 넘침(스크롤 필요): %s" % sug_box["bottom"])
            host.screenshot(path=os.path.join(OUT, "02-pick-suggestions-mobile.png"))
            sug_titles = host.evaluate("() => Array.from(document.querySelectorAll('#pick-suggest button b')).map(b=>b.textContent)")
            print("   추천 주제:", sug_titles)
            host.click("#pick-suggest button:nth-of-type(2)")
            host.wait_for_timeout(2200)
            state = call("GET", "/api/room", user=HOST)[1]
            topic_title = ((state or {}).get("room") or {}).get("topic", {}).get("title")
            print("   추천 클릭 후 상태:", ((state or {}).get("room") or {}).get("status"), "| 주제:", topic_title)
            if ((state or {}).get("room") or {}).get("status") != "debating":
                failures.append("추천 주제를 눌러도 토론이 시작되지 않음")
            if sug_titles and topic_title and sug_titles[1].replace("🎲 ", "").strip() != topic_title.strip():
                failures.append("누른 추천 주제와 실제 주제가 다름: %r vs %r" % (sug_titles[1], topic_title))

            mission = host.evaluate(FILTER_JS, "#mission-card")
            print("\n== 모바일 미션 카드:", json.dumps(mission, ensure_ascii=False))
            if not mission or mission["h"] < 60:
                failures.append("모바일에서 항해 미션 카드가 보이지 않음")
            else:
                if mission["bottom"] > mission["vh"] + 2:
                    failures.append("미션 카드가 화면 아래로 넘침: %s > %s" % (mission["bottom"], mission["vh"]))
                if mission["right"] > mission["vw"] + 2 or mission["left"] < -2:
                    failures.append("미션 카드가 가로로 넘침: %s" % mission)
            legs = host.evaluate("() => Array.from(document.querySelectorAll('#mc-legs .mc-leg')).map(r=>r.textContent)")
            stage_txt = host.evaluate("() => document.querySelector('#mc-stage').textContent")
            reward_txt = host.evaluate("() => document.querySelector('#mc-reward').textContent")
            naxt = host.evaluate("() => document.querySelector('#mc-next').textContent")
            print("   단계:", stage_txt, "| 다음:", naxt)
            print("   미션:", legs)
            print("   보상:", reward_txt)
            if len(legs) != 3:
                failures.append("미션 항목이 3개가 아님: %s" % legs)
            if not stage_txt.strip() or not reward_txt.strip():
                failures.append("미션 카드 문구가 비어 있음")
            host.screenshot(path=os.path.join(OUT, "03-mission-card-mobile.png"))
            host.locator("#mission-card").screenshot(path=os.path.join(OUT, "04-mission-card-only.png"))

            # =========================================================== (a) 타이핑 중 새 주장
            ctx_guest = make_ctx(GUEST, "관찰자", {"width": 390, "height": 844})
            guest = enter(ctx_guest, diag=True)
            guest.wait_for_timeout(1500)
            guest.click("#btn-claim")
            guest.wait_for_selector("#claim-sheet:not(.hidden)", timeout=10000)
            draft = "내 주장을 쓰는 중인데 상대 주장이 또렷이 보여야 합니다."
            guest.fill("#claim-input", draft)
            guest.wait_for_timeout(400)
            # 다른 사람이 주장을 올린다
            st, _ = call("POST", "/api/claim", {"body": "먼저 사과하는 쪽이 더 용기 있는 사람이라고 생각해요."}, user=MOVER)
            print("\n== 다른 사람 주장 등록:", st)
            guest.wait_for_timeout(2600)

            scrim = guest.evaluate(FILTER_JS, "#room-scrim")
            live = guest.evaluate(FILTER_JS, "#claim-live")
            body = guest.evaluate(FILTER_JS, "#claim-live-body")
            live_text = guest.evaluate("() => document.querySelector('#claim-live-body').textContent")
            author = guest.evaluate("() => document.querySelector('#claim-live-author').textContent")
            badge_visible = guest.evaluate(
                "() => { const b=document.querySelector('#claim-live-new');"
                " return !!(b && !b.classList.contains('hidden')); }")
            toasts = guest.evaluate("() => window.__toasts.slice(-5)")
            print("   스크림:", json.dumps(scrim, ensure_ascii=False))
            print("   무대 카드:", json.dumps(live, ensure_ascii=False))
            print("   본문:", json.dumps(body, ensure_ascii=False))
            print("   글:", live_text, "| 작성자:", author)
            print("   새 주장 배지:", badge_visible, "| 토스트:", toasts)
            if not live or live["h"] < 40:
                failures.append("주장 시트 안 '지금 무대' 카드가 없음")
            if body and (body["opacity"] != "1" or body["filter"] not in ("none", "")):
                failures.append("무대 본문이 흐려짐: opacity=%s filter=%s" % (body["opacity"], body["filter"]))
            if scrim and scrim["backdrop"] not in ("none", ""):
                failures.append("타이핑 중 배경이 blur 처리됨: %s" % scrim["backdrop"])
            if "먼저 사과하는" not in (live_text or ""):
                failures.append("타이핑 중 새 주장이 무대 카드에 반영되지 않음: %r" % live_text)
            if not badge_visible:
                failures.append("'새 주장' 배지가 뜨지 않음")
            if not any("새 주장" in t for t in toasts):
                failures.append("새 주장 토스트가 없음: %s" % toasts)
            guest.screenshot(path=os.path.join(OUT, "05-composer-live-mobile.png"))

            # 초안이 남아 있는지 + 공감 버튼으로 답장 시트로 이동
            draft_now = guest.evaluate("() => document.querySelector('#claim-input').value")
            guest.click("#claim-live-agree")
            guest.wait_for_timeout(700)
            reply_open = guest.evaluate(
                "() => { const b=document.querySelector('#reply-bar');"
                " return !!b && !b.classList.contains('hidden'); }")
            sheet_closed = guest.evaluate(
                "() => document.querySelector('#claim-sheet').classList.contains('hidden')")
            draft_after = guest.evaluate("() => document.querySelector('#claim-input').value")
            reply_kind = guest.evaluate(
                "() => { const k=document.querySelector('#reply-bar .kind.on'); return k ? k.textContent : ''; }")
            print("\n== 공감 버튼 → 답장 바:", reply_open, "| 시트 닫힘:", sheet_closed,
                  "| 초안 유지:", draft_after == draft, "| 종류:", reply_kind)
            if not sheet_closed:
                failures.append("무대 카드에서 공감을 눌러도 주장 시트가 닫히지 않음")
            if draft_now != draft:
                failures.append("타이핑 중 초안이 사라짐: %r" % draft_now)
            if not reply_open:
                failures.append("무대 카드의 공감 버튼이 답장 시트를 열지 못함")
            if draft_after != draft:
                failures.append("답장 시트로 넘어가며 초안이 사라짐: %r" % draft_after)
            guest.screenshot(path=os.path.join(OUT, "06-reply-from-composer-mobile.png"))
            # 실제로 답장을 남겨 서버에 반영되는지
            guest.fill("#reply-input", "타이핑 중에 읽고 바로 공감을 남겼습니다.")
            guest.click("#reply-send")
            guest.wait_for_timeout(1600)
            _, st_now = call("GET", "/api/room", user=GUEST)
            cur = ((st_now or {}).get("stage") or {}).get("current") or {}
            print("   답장 후 무대 공감 수:", cur.get("agrees"), "| 반박:", cur.get("disagrees"))
            if not (cur.get("agrees") or 0) >= 1:
                failures.append("무대 카드의 공감 버튼으로 남긴 답장이 서버에 반영되지 않음")

            # =========================================================== (b) 타인 이동 롤백
            # 이동하는 승무원을 자기 시작 지점에 먼저 세워 두고(관찰자가 위치를 익히도록) 기다린다
            _, mover_state = call("GET", "/api/room", user=MOVER)
            mover_me = (mover_state or {}).get("me") or {}
            start_x = round(float(mover_me.get("x") or 320))
            start_y = round(float(mover_me.get("y") or 430))
            call("POST", "/api/room/move", {"x": start_x, "y": start_y, "dir": "right", "moving": 0}, user=MOVER)
            print("   이동 시작 지점: (%s, %s)" % (start_x, start_y))
            guest.wait_for_timeout(2600)

            guest.evaluate("""() => {
              window.__samples = [];
              const tick = () => {
                const s = window.__agoraPeek ? window.__agoraPeek() : null;
                if (s && s.others) window.__samples.push({t: performance.now(), o: s.others});
                if (window.__samples.length < 6000) requestAnimationFrame(tick);
              };
              requestAnimationFrame(tick);
            }""")
            print("\n== 다른 승무원 이동 관찰 (약 7초)")
            y = float(start_y)
            x = float(start_x)
            goal = min(560.0, float(start_x) + 150.0)
            t0 = time.time()
            while time.time() - t0 < 7:          # 한 방향으로만 걷는다(뒤로 가는 목표 없음)
                x = min(goal, x + 8.0)
                call("POST", "/api/room/move", {"x": x, "y": y, "dir": "right",
                                                "moving": 0 if x >= goal else 1}, user=MOVER)
                time.sleep(0.25)
            time.sleep(0.8)
            samples = guest.evaluate("() => window.__samples")
            back_jumps = []
            max_dx = 0.0
            for a, b in zip(samples, samples[1:]):
                xa = (a["o"].get(MOVER) or {}).get("x")
                xb = (b["o"].get(MOVER) or {}).get("x")
                if xa is None or xb is None:
                    continue
                dx = xb - xa
                max_dx = max(max_dx, abs(dx))
                if dx < -8:      # 멈출 때 몇 px 되돌아오는 건 정상, 수십 px 튀는 것이 롤백
                    back_jumps.append((round(xa, 1), round(xb, 1), round(dx, 1)))
            tail = [s for s in samples[-40:] if (s["o"].get(MOVER) or {}).get("x") is not None]
            end_x = (tail[-1]["o"][MOVER]["x"] if tail else None)
            print("   프레임 샘플:", len(samples), "| 한 프레임 최대 이동:", round(max_dx, 2), "px")
            print("   뒤로 튄 프레임(<-8px):", len(back_jumps), back_jumps[:6])
            print("   마지막 화면 x:", None if end_x is None else round(end_x, 1), "| 서버 목표 x:", round(x, 1))
            if not samples:
                failures.append("이동 관찰 샘플이 없음(진단 훅 미동작)")
            elif not tail:
                failures.append("다른 승무원 캐릭터가 화면 객체에 나타나지 않음")
            else:
                if len(back_jumps) > 0:
                    failures.append("타인 캐릭터가 뒤로 튐 %d회: %s" % (len(back_jumps), back_jumps[:6]))
                if abs(end_x - x) > 40:
                    failures.append("타인 캐릭터가 목표를 따라가지 못함: %s vs %s" % (end_x, x))
            guest.screenshot(path=os.path.join(OUT, "07-move-smooth-mobile.png"))

            # =========================================================== (d) 정원 여유 + 요약 등급
            _, state = call("GET", "/api/room", user=HOST)
            print("\n== 방 정원:", (state or {}).get("room", {}).get("capacity"),
                  "| 승무원:", len((state or {}).get("crew") or []))
            cap = ((state or {}).get("room") or {}).get("capacity") or 0
            crew_n = len((state or {}).get("crew") or [])
            if cap <= crew_n:
                notes.append("이 방은 AI 없이 시작해 정원 여유 확인 대상 아님 (capacity=%s, crew=%s)" % (cap, crew_n))

            ctx_host.close()
            ctx_guest.close()

            # ---------------- AI 태우고 출항 + 다른 사람 입장 (API)
            host2 = "web_fb2-host-04"
            call("POST", "/api/lobby/enter", {"nickname": "AI대장", "x": 700, "y": 1100}, user=host2)
            _, ps2 = call("POST", "/api/ships", {"capacity": 2, "nickname": "AI대장"}, user=host2)
            ship2 = (ps2 or {}).get("ship") or {}
            code2 = ship2.get("id") or ship2.get("code")
            st, started = call("POST", "/api/start", {"with_ai": True, "auto_topic": True}, user=host2)
            cap2 = ((started or {}).get("room") or {}).get("capacity")
            print("\n== AI 태우고 출항:", st, "| 정원:", cap2,
                  "| 승무원:", len((started or {}).get("crew") or []),
                  "| 주제:", ((started or {}).get("room") or {}).get("topic", {}).get("title"))
            if st != 200:
                failures.append("AI 태우고 출항 실패: %s" % st)
            joiner = "web_fb2-join-05"
            call("POST", "/api/lobby/enter", {"nickname": "합류", "x": 700, "y": 1100}, user=joiner)
            st_join, joined = call("POST", "/api/board", {"room_id": code2, "nickname": "합류"}, user=joiner)
            print("   AI 출항 방에 다른 사람 입장:", st_join,
                  "| 사람 수:", ((joined or {}).get("room") or {}).get("human_count"))
            if st_join != 200:
                failures.append("AI를 태운 방에 다른 사람이 못 들어옴: %s %s" % (st_join, joined))

            _, q = call("POST", "/api/quick", {}, user="web_fb2-quick-06")
            qcap = ((q or {}).get("room") or {}).get("capacity")
            qcrew = len((q or {}).get("crew") or [])
            print("   AI랑 바로 체험 정원:", qcap, "| 승무원:", qcrew)
            if not qcap or qcap <= qcrew:
                failures.append("AI랑 바로 체험의 정원에 여유가 없음: capacity=%s crew=%s" % (qcap, qcrew))

            # ---------------- 항해 요약 등급 (API)
            for i in range(4):
                st, _ = call("POST", "/api/claim", {"body": "요약 등급용 주장 %d — 항해를 마무리합니다." % (i + 1)}, user=HOST)
                time.sleep(3.2)
            call("POST", "/api/reply", {"claim_id": ((call("GET", "/api/room", user=GUEST)[1] or {})
                                                      .get("stage") or {}).get("current", {}).get("id") or 1,
                                        "kind": "agree", "body": "좋은 주장이에요."}, user=GUEST)
            st, ended = call("POST", "/api/end", {}, user=HOST)
            summary = (ended or {}).get("summary") or {}
            print("\n== 항해 요약: 등급", summary.get("grade"), summary.get("title"),
                  "| 점수", summary.get("score"), "| 배지",
                  [(b["label"], b["got"]) for b in summary.get("badges") or []])
            if not summary.get("grade"):
                failures.append("요약에 항해 등급이 없음")

            # ---------------- 데스크톱 화면
            host3 = "web_fb2-desk-07"
            call("POST", "/api/lobby/enter", {"nickname": "데스크톱", "x": 700, "y": 1100}, user=host3)
            _, ps3 = call("POST", "/api/ships", {"capacity": 4, "nickname": "데스크톱"}, user=host3)
            s3 = (ps3 or {}).get("ship") or {}
            code3 = s3.get("id") or s3.get("code")
            call("POST", "/api/start", {"with_ai": True, "auto_topic": True}, user=host3)
            call("POST", "/api/claim", {"body": "데스크톱 화면 점검용 주장입니다. 미션 카드가 잘 보여야 합니다."}, user=host3)
            ctx_desk = make_ctx(host3, "데스크톱", {"width": 1280, "height": 800})
            page = ctx_desk.new_page()
            page.goto("%s/?room=%s" % (BASE, code3), wait_until="load")
            page.wait_for_selector("#gate-enter", timeout=15000)
            page.click("#gate-enter")
            page.wait_for_selector("#room:not(.hidden)", timeout=20000)
            page.wait_for_timeout(2500)
            desk_mission = page.evaluate(FILTER_JS, "#mission-card")
            print("\n== 데스크톱 미션 카드:", json.dumps(desk_mission, ensure_ascii=False))
            if not desk_mission or desk_mission["h"] < 60:
                failures.append("데스크톱에서 미션 카드가 보이지 않음")
            elif desk_mission["right"] > desk_mission["vw"] + 2:
                failures.append("데스크톱 미션 카드가 가로로 넘침")
            page.screenshot(path=os.path.join(OUT, "08-desktop-mission.png"))
            page.click("#btn-claim")
            page.wait_for_selector("#claim-sheet:not(.hidden)", timeout=8000)
            page.wait_for_timeout(500)
            page.screenshot(path=os.path.join(OUT, "09-desktop-composer.png"))
            desk_live = page.evaluate(FILTER_JS, "#claim-live")
            if not desk_live:
                failures.append("데스크톱에서 무대 카드가 없음")

            # ---- 항해 요약 카드(등급·배지)와 결과 이미지
            page.click(".sheet-close[data-room-close]")
            page.wait_for_timeout(400)
            for i in range(3):
                call("POST", "/api/claim", {"body": "요약 카드 점검 주장 %d — 등급과 배지가 보여야 합니다." % (i + 1)},
                     user=host3)
                time.sleep(3.2)
            call("POST", "/api/end", {}, user=host3)
            page.wait_for_selector("#summary-main:not(.hidden)", timeout=20000)
            page.wait_for_timeout(1500)
            rank = page.evaluate(FILTER_JS, "#summary-rank")
            rank_txt = page.evaluate("""() => {
              const g = document.querySelector('#summary-grade');
              const t = document.querySelector('#summary-title');
              const n = document.querySelector('#summary-rank-note');
              const b = Array.from(document.querySelectorAll('#summary-badges .sr-badge')).map(x=>x.textContent);
              return {grade: g && g.textContent, title: t && t.textContent,
                      note: n && n.textContent, badges: b};
            }""")
            print("\n== 요약 등급 카드:", json.dumps(rank, ensure_ascii=False))
            print("   ", json.dumps(rank_txt, ensure_ascii=False))
            if not rank or rank["h"] < 40:
                failures.append("요약 화면에 항해 등급 카드가 없음")
            if not rank_txt.get("grade"):
                failures.append("요약 등급 글자가 비어 있음")
            if len(rank_txt.get("badges") or []) < 3:
                failures.append("요약 배지가 표시되지 않음: %s" % rank_txt.get("badges"))
            page.screenshot(path=os.path.join(OUT, "10-desktop-summary.png"))

            # 결과 카드 이미지(캔버스)도 등급·배지를 그리는지 — 캔버스를 DOM에 잠깐 붙여 캡처
            page.evaluate("""() => {
              const orig = HTMLCanvasElement.prototype.toBlob;
              HTMLCanvasElement.prototype.toBlob = function(cb, type){
                window.__lastCard = this;
                return orig.call(this, function(b){ if (cb) cb(b); }, type);
              };
            }""")
            try:
                with page.expect_download(timeout=15000) as dl:
                    page.click("#btn-card")
                path = os.path.join(OUT, "11-summary-card.png")
                dl.value.save_as(path)
                print("   결과 카드 저장:", path)
            except Exception as exc:
                notes.append("결과 카드 다운로드 캡처 실패: %s" % exc)
            try:
                page.evaluate("""() => { const cv = window.__lastCard; if (cv){
                    cv.id = 'captured-card'; cv.style.cssText='position:fixed;left:0;top:0;z-index:999;max-width:96vw';
                    document.body.appendChild(cv); } }""")
                page.wait_for_timeout(500)
                page.locator("#captured-card").screenshot(path=os.path.join(OUT, "12-summary-card-inline.png"))
            except Exception as exc:
                notes.append("결과 카드 화면 캡처 실패: %s" % exc)
            ctx_desk.close()
            browser.close()

        print("\n저장된 화면:", OUT)
        if notes:
            print("\n참고:")
            for n in notes:
                print("  -", n)
        if failures:
            print("\n실패 %d건:" % len(failures))
            for f in failures:
                print("  ✗", f)
            return 1
        print("\n모든 점검 통과")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
