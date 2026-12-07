"""실제 방에서 사람 발언 → AI 승무원 공감/반박이 어떻게 나오는지 확인하는 프로브.

브라우저 없이 HTTP로 한 항해를 만들어(사람 1 + AI 3) 주제를 직접 띄우고,
사람 주장 2개와 반박 답글 1개를 올린 뒤 공개된 AI 응답을 모아 출력한다.

    python tests/live_dialog_probe.py                       # 로컬 5077
    BASE_URL=https://space-agora.onrender.com python tests/live_dialog_probe.py
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = (os.environ.get("BASE_URL") or "http://127.0.0.1:5077").rstrip("/")
USER = os.environ.get("PROBE_USER") or "probe-%d" % int(time.time())
USER2 = os.environ.get("PROBE_USER2") or (USER + "-b")
WAIT = float(os.environ.get("PROBE_WAIT", "30"))

TOPIC = {
    "title": "AI가 만든 그림도 예술인가",
    "question": "AI가 그린 그림과 사람이 그린 그림을 같은 예술로 볼 수 있을까?",
}
CLAIMS = [
    "AI는 감정이 없으니까 사람이 그린 그림이랑 같다고 볼 수 없어. 결국 감동은 사람이 만든 거에서 나오는 거 아닐까?",
    "나는 돈이 많으면 하고 싶은 걸 다 할 수 있으니까 좋은 삶이라고 생각해. 없는 사람은 선택지가 없잖아.",
]


def call(method, path, body=None, expect=200, user=None):
    req = urllib.request.Request(
        BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    req.add_header("X-User", user or USER)
    try:
        with urllib.request.urlopen(req, timeout=25) as res:
            raw = res.read().decode()
            status = res.status
    except urllib.error.HTTPError as err:
        raw = err.read().decode()
        status = err.code
    if status != expect:
        print("!! %s %s -> %s %s" % (method, path, status, raw[:200]))
    try:
        return json.loads(raw or "null")
    except Exception:
        return None


def wait_debating(limit=90):
    for _ in range(limit * 2):
        data = call("GET", "/api/room")
        room = (data or {}).get("room")
        if room and room.get("status") == "debating":
            return data
        time.sleep(0.5)
    return None


def collect(seconds, seen=None):
    """공개된 AI 주장·답글을 모은다."""
    seen = seen if seen is not None else {}
    end = time.time() + seconds
    while time.time() < end:
        data = call("GET", "/api/room")
        stage = (data or {}).get("stage") or {}
        cur = stage.get("current") or {}
        for r in cur.get("replies") or []:
            key = (cur.get("id"), r.get("nickname"), r.get("body"))
            if r.get("is_ai"):
                seen[key] = r
        time.sleep(1.0)
    return seen


def main():
    print("대상:", BASE, "/ 사용자:", USER)
    call("POST", "/api/lobby/enter", {"nickname": "프로브"})
    ship = call("POST", "/api/ships", {"capacity": 4, "nickname": "프로브"})
    rid = ((ship or {}).get("ship") or {}).get("id")
    print("방:", rid)
    call("POST", "/api/board", {"room_id": rid})
    call("POST", "/api/start", {"with_ai": True})
    pick = call("POST", "/api/pick", TOPIC)
    status = ((pick or {}).get("room") or {}).get("status")
    if status != "debating":
        data = wait_debating()
        status = ((data or {}).get("room") or {}).get("status")
    print("상태:", status, "/ 주제:", ((pick or {}).get("room") or {}).get("topic"))

    # 두 번째 승무원이 같은 방에 탑승해 반대편 주장을 올린다
    call("POST", "/api/lobby/enter", {"nickname": "민수"}, user=USER2)
    call("POST", "/api/board", {"room_id": rid, "nickname": "민수"}, user=USER2)

    seen = {}
    for i, body in enumerate(CLAIMS):
        print("\n[사람 주장 %d] %s" % (i + 1, body))
        who = USER2 if i == 1 else USER
        res = call("POST", "/api/claim", {"body": body}, user=who)
        cur = ((res or {}).get("stage") or {}).get("current") or {}
        cid = cur.get("id")
        seen = collect(WAIT, seen)
        print("  (공개된 AI 답글)")
        for r in list(collect(0.5, seen).values()):
            if r.get("body"):
                print("   -", r.get("nickname"), "/", r.get("kind"), ":", r.get("body"))
        # 첫 주장에 사람 반박을 달아 AI의 후속 반응까지 본다
        if i == 0 and cid:
            print("\n[사람 반박] 그렇게 말하면 AI 화가가 억울하지 않을까?")
            call("POST", "/api/reply", {"claim_id": cid, "kind": "disagree",
                                        "body": "그렇게 말하면 AI 화가 억울하지 않을까? 사람이 시킨 대로 그린 것뿐인데."})
            before = len(seen)
            seen = collect(WAIT, seen)
            for r in list(collect(0.5, seen).values())[before:]:
                if r.get("body"):
                    print("   -", r.get("nickname"), "/", r.get("kind"), ":", r.get("body"))

    print("\n=== 이 방의 AI 발언 전체 ===")
    data = call("GET", "/api/room")
    stage = (data or {}).get("stage") or {}
    cur = stage.get("current") or {}
    print("[무대 주장]", cur.get("nickname"), ":", cur.get("body"))
    for r in cur.get("replies") or []:
        print("  -", r.get("nickname"), "/", r.get("kind"), ":", r.get("body"))
    for item in stage.get("timeline") or []:
        if item.get("is_ai"):
            print("[AI 주장]", item.get("nickname"), ":", item.get("body"))


if __name__ == "__main__":
    main()
