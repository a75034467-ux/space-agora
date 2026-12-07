"""모바일(390×844) 화면 점검 — 긴 주제 줄바꿈과 주장·공감·반박 반복 동작.

로컬 서버를 띄우고, 아주 긴 주제(제목 34자·질문 200자 안팎)로 토론을 연 뒤
Playwright(Chromium)로 390×844 화면에서

  1. 선실 상단 주제 바의 제목·질문이 … 로 잘리지 않고 줄바꿈되어 전부 보이는지
     (white-space, scrollWidth/scrollHeight, 잘린 글자 수 비교)
  2. 주장을 5번 연속으로 올려도 막히지 않는지
  3. 같은 주장에 공감·반박을 4번 연속으로 달아도 막히지 않는지

를 확인하고 스크린샷을 남긴다.

    python tests/mobile_view_test.py [출력폴더]
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("MOBILE_TEST_PORT", "5099"))
DATA_DIR = "/tmp/space-agora-mobile-test"
BASE = "http://127.0.0.1:%d" % PORT
UID = "web_mobile-0001"
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PKG, "..", "reports", "space-agora-mobile")

LONG_TITLE = "우리가 남을 도울 때 진짜 동기는 이타심일까 아니면 자기만족일까"
LONG_QUESTION = ("누군가를 돕는 일은 대개 좋은 일로 여겨지지만, 그 안에는 인정받고 싶은 마음이나 "
                 "불편한 상황을 피하려는 계산도 섞여 있을 수 있습니다. 순수한 이타심은 정말 존재하는지, "
                 "아니면 모든 도움에는 나를 위한 이유가 있는지 이야기해 봅시다.")

failures = []
notes = []


def call(method, path, body=None, user=UID, expect=200):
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


def wait_health(tries=80):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as res:
                if res.status == 200:
                    return True
        except Exception:
            time.sleep(0.25)
    return False


def main():
    shutil.rmtree(DATA_DIR, ignore_errors=True)
    env = dict(os.environ)
    env["PORT"] = str(PORT)
    env["DATA_DIR"] = DATA_DIR
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=PKG, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        if not wait_health():
            print("서버가 뜨지 않았습니다.")
            return 1

        # ---- 방 준비: 방 생성 → AI 승무원 태우고 출항 → 아주 긴 주제로 시작
        _, ps = call("POST", "/api/ships", {"capacity": 4, "nickname": "모바일"})
        code = (((ps or {}).get("ship") or {}).get("id")
                or ((ps or {}).get("ship") or {}).get("code"))
        if not code:
            print("방 생성 실패:", ps)
            return 1
        call("POST", "/api/start", {"with_ai": True})
        _, room = call("GET", "/api/room")
        pick = ((room or {}).get("pick") or {})
        picker = pick.get("user_id")
        call("POST", "/api/pick", {"title": LONG_TITLE, "question": LONG_QUESTION}, user=picker or UID)
        _, room = call("GET", "/api/room")
        topic = ((room or {}).get("room") or {}).get("topic") or {}
        print("방:", code, "| 상태:", ((room or {}).get("room") or {}).get("status"))
        print("서버가 저장한 제목(%d자): %s" % (len(topic.get("title") or ""), topic.get("title")))
        print("서버가 저장한 질문(%d자): %s" % (len(topic.get("question") or ""), topic.get("question")))

        from playwright.sync_api import sync_playwright

        os.makedirs(OUT, exist_ok=True)
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            ctx = browser.new_context(viewport={"width": 390, "height": 844},
                                      device_scale_factor=2, is_mobile=True, has_touch=True,
                                      locale="ko-KR")
            ctx.add_init_script(
                "try{localStorage.setItem('agora_visitor_id','%s');"
                "localStorage.setItem('agora.nick','모바일');"
                "localStorage.setItem('agora.guide_seen','1');}catch(e){}"
                "window.__toasts=[];"
                "document.addEventListener('DOMContentLoaded',function(){"
                "  new MutationObserver(function(ms){ms.forEach(function(m){"
                "    m.addedNodes.forEach(function(n){if(n.nodeType===1&&n.classList&&n.classList.contains('toast'))"
                "      window.__toasts.push(n.textContent);});});})"
                "  .observe(document.body,{childList:true,subtree:true});});" % UID)
            page = ctx.new_page()
            page.goto("%s/?room=%s" % (BASE, code), wait_until="load")
            page.wait_for_selector("#gate-enter", timeout=15000)
            page.click("#gate-enter")
            page.wait_for_selector("#room:not(.hidden)", timeout=20000)
            page.wait_for_timeout(2500)

            def metrics(sel):
                return page.evaluate(
                    "sel => { const el = document.querySelector(sel);"
                    " if(!el) return null; const cs = getComputedStyle(el);"
                    " const r = el.getBoundingClientRect();"
                    " return {text: el.textContent, whiteSpace: cs.whiteSpace,"
                    "  textOverflow: cs.textOverflow, overflowX: cs.overflowX,"
                    "  clientW: el.clientWidth, scrollW: el.scrollWidth,"
                    "  clientH: el.clientHeight, scrollH: el.scrollHeight,"
                    "  lineHeight: parseFloat(cs.lineHeight)||0,"
                    "  top: Math.round(r.top), height: Math.round(r.height),"
                    "  visible: r.height > 0 && r.bottom > 0 && r.top < innerHeight}; }", sel)

            print("\n== 상단 주제 바 (390×844)")
            for sel, want in (("#room-topic-title", topic.get("title") or ""),
                              ("#room-question", topic.get("question") or "")):
                m = metrics(sel)
                print(" ", sel, json.dumps(m, ensure_ascii=False))
                if not m or not m["visible"]:
                    failures.append("%s 가 화면에 보이지 않음" % sel)
                    continue
                if m["whiteSpace"] == "nowrap":
                    failures.append("%s 가 white-space:nowrap" % sel)
                if m["scrollW"] > m["clientW"] + 1:
                    failures.append("%s 가로로 잘림 scrollW=%s clientW=%s" % (sel, m["scrollW"], m["clientW"]))
                if m["scrollH"] > m["clientH"] + 1:
                    failures.append("%s 세로로 잘림 scrollH=%s clientH=%s" % (sel, m["scrollH"], m["clientH"]))
                if m["text"].strip().replace("\n", "") != want.strip():
                    failures.append("%s 텍스트 불일치: %r vs %r" % (sel, m["text"], want))
                lines = round(m["height"] / m["lineHeight"]) if m["lineHeight"] else 0
                print("    줄 수:", lines, "| 높이:", m["height"])
                if lines < 2:
                    notes.append("%s 는 한 줄로 들어감(짧은 화면 폭)" % sel)

            # 주제 바가 아래 선실/패널을 화면 밖으로 밀어내지 않는지
            layout = page.evaluate("""() => {
                const q = s => { const e = document.querySelector(s); if(!e) return null;
                    const r = e.getBoundingClientRect();
                    return {top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height)}; };
                return {rbar: q('.rbar'), cabin: q('.cabin-stage'), panel: q('#stage-panel'),
                        vh: innerHeight, docH: document.documentElement.scrollHeight};
            }""")
            print("  레이아웃:", json.dumps(layout, ensure_ascii=False))
            if layout["panel"] and layout["panel"]["bottom"] > layout["vh"] + 2:
                failures.append("하단 패널이 화면 밖으로 밀림: %s" % layout["panel"])
            if layout["docH"] > layout["vh"] + 2:
                failures.append("문서가 세로로 넘침 docH=%s vh=%s" % (layout["docH"], layout["vh"]))

            page.screenshot(path=os.path.join(OUT, "01-mobile-room-long-topic.png"))
            try:
                page.locator(".rbar").screenshot(path=os.path.join(OUT, "02-topic-bar.png"))
            except Exception as exc:
                notes.append("주제 바 요소 캡처 실패: %s" % exc)

            # ---- 주장 5번
            print("\n== 주장 5번 연속")
            claimed = 0
            for i in range(5):
                if i:
                    page.wait_for_timeout(3300)
                page.click("#btn-claim")
                page.wait_for_selector("#claim-sheet:not(.hidden)", timeout=8000)
                page.fill("#claim-input", "모바일 점검 주장 %d번째 — 횟수 제한 없이 올라가야 합니다." % (i + 1))
                page.click("#claim-send")
                page.wait_for_timeout(900)
                err = page.evaluate("() => { const e=document.querySelector('#claim-err');"
                                    " return e && !e.classList.contains('hidden') ? e.textContent : ''; }")
                if err:
                    print("   %d번째 실패: %s" % (i + 1, err))
                    failures.append("주장 %d번째가 화면에서 막힘: %s" % (i + 1, err))
                else:
                    claimed += 1
                body = page.evaluate("() => document.querySelector('#spot-body').textContent")
                print("   %d번째 → 스포트라이트: %s" % (i + 1, body[:40]))
            print("  화면에서 올린 주장:", claimed, "/5")
            if claimed < 5:
                failures.append("화면에서 주장 5번이 막힘: %d/5" % claimed)
            page.screenshot(path=os.path.join(OUT, "03-after-claims.png"))

            # ---- 같은 주장에 공감·반박 4번
            print("\n== 같은 주장에 공감·반박 4번 연속")
            replied = 0
            for i in range(4):
                page.wait_for_timeout(3300)
                page.click("#cta-agree" if i % 2 == 0 else "#cta-disagree")
                page.wait_for_selector("#reply-bar:not(.hidden)", timeout=8000)
                page.fill("#reply-input", "같은 주장에 %d번째로 답합니다." % (i + 1))
                page.click("#reply-send")
                page.wait_for_timeout(1000)
                txt = page.evaluate("() => (document.querySelector('#spot-replies')||{}).innerText || ''")
                if ("%d번째로 답합니다." % (i + 1)) in txt:
                    replied += 1
                else:
                    failures.append("공감·반박 %d번째가 화면에 안 보임" % (i + 1))
                print("   %d번째 → 답 목록 길이: %d" % (i + 1, txt.count("번째로 답합니다")))
            print("  화면에 남은 내 답:", replied, "/4")
            if replied < 4:
                failures.append("화면에서 공감·반박 4번이 막힘: %d/4" % replied)

            toasts = page.evaluate("() => (window.__toasts||[]).slice(-12)")
            print("  토스트 기록:", toasts)
            bad = [t for t in toasts if ("제한" in t or "너무 빨리" in t or "채웠" in t or "세 번" in t)]
            if bad:
                failures.append("제한 안내 토스트가 떴음: %s" % bad)
            page.screenshot(path=os.path.join(OUT, "04-after-replies.png"))

            # 좁은 화면(360px)에서도 확인
            page.set_viewport_size({"width": 360, "height": 800})
            page.wait_for_timeout(700)
            m = metrics("#room-topic-title")
            print("\n== 360px 폭에서 제목:", m["scrollW"], "/", m["clientW"], "| 높이:", m["height"])
            if m["scrollW"] > m["clientW"] + 1:
                failures.append("360px 에서 제목이 가로로 잘림")
            page.screenshot(path=os.path.join(OUT, "05-360px.png"))

            # 가로로 누운 휴대폰(667×375)에서도 잘리지 않고 화면 안에 들어오는지
            page.set_viewport_size({"width": 667, "height": 375})
            page.wait_for_timeout(700)
            m = metrics("#room-topic-title")
            land = page.evaluate("""() => {
                const q = s => { const e = document.querySelector(s); if(!e) return null;
                    const r = e.getBoundingClientRect();
                    return {top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height)}; };
                return {rbar: q('.rbar'), cabin: q('.cabin-stage'), panel: q('#stage-panel'),
                        vh: innerHeight, vw: innerWidth};
            }""")
            print("== 가로 667×375 — 제목 높이:", m["height"], "| 레이아웃:", json.dumps(land, ensure_ascii=False))
            if m["scrollW"] > m["clientW"] + 1:
                failures.append("가로 화면에서 제목이 가로로 잘림")
            if land["panel"] and land["panel"]["bottom"] > land["vh"] + 2:
                failures.append("가로 화면에서 하단 패널이 화면 밖으로 밀림: %s" % land["panel"])
            page.screenshot(path=os.path.join(OUT, "06-landscape.png"))
            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    print()
    if notes:
        print("참고:")
        for n in notes:
            print(" -", n)
    if failures:
        print("실패 %d건:" % len(failures))
        for f in failures:
            print(" -", f)
        return 1
    print("모바일 점검 통과 · 스크린샷:", os.path.abspath(OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
