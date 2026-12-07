"""AI 승무원 맥락 대화 품질 테스트.

서버·브라우저 없이 `app.py`의 발언 분석·응답 생성 함수만으로 확인한다.

  · 사람 발언을 실제로 인용하는가 (22자 기계적 자르기·어절 중간 끊김이 없는가)
  · 발언의 근거·개념을 받아치고, 주제와 동떨어진 말은 주제로 되돌리는가
  · 소크라테스·플라톤·니체가 같은 문장을 돌려쓰지 않는가
  · 한 라운드에서 같은 문장이 반복되지 않는가
  · 직전에 누가 무슨 말을 했는지 이어받는가
  · 공감/반박 버튼과 말투가 어긋나지 않는가

    python tests/dialog_quality_test.py
"""
import os
import random
import re
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DATA_DIR", "/tmp/space-agora-quality-test")
sys.path.insert(0, PKG)

import app  # noqa: E402

PERSONAS = ("socrates", "plato", "nietzsche")
OLD_CANNED = (
    "그렇게 보는 눈이면 원본에 조금 더 가까워지네",
    "그 말이 불편한 사람이 누구인지 보게",
    "아름다운 결론이지만 참은 아닐 수 있네",
    "그 말은 우리를 조용히 재우는 자장가일세",
    "방향이 옳네",
    "도구가 무엇을 만들었는지는 결과만 봐서는 알 수 없네",
)

failures = []
checks = [0]


def check(name, cond, detail=""):
    checks[0] += 1
    if not cond:
        failures.append("%s — %s" % (name, detail or "실패"))
        print("  ✗ %s  %s" % (name, detail))
        return False
    return True


class Room(dict):
    def __getitem__(self, key):
        return self.get(key)


def room(title, question):
    return Room(topic_id="custom", title=title, question=question, custom=1,
                round_no=1, accent="#c9a7ff")


def ctx_of(r, nick="대나무", prev=None, replies=None):
    return {"nick": nick, "topic": app.topic_focus(dict(r)),
            "prev": prev or [], "replies": replies or []}


def quotes(line):
    return re.findall(r"‘([^’]{2,})’", line)


# 실제 사람들이 쓸 법한 입력 — 짧은 말·구어체·반박·질문·경험담·주제별 논쟁
CASES = (
    ("AI가 만든 그림도 예술인가",
     "AI가 그린 그림과 사람이 그린 그림을 같은 예술로 볼 수 있을까?",
     "AI는 감정이 없으니까 사람이 그린 그림이랑 같다고 볼 수 없어. 결국 감동은 사람이 만든 거에서 나오는 거 아닐까?",
     ("감정", "감동")),
    ("아침에 일어나기 힘든 이유",
     "알람을 맞춰도 일어나지 못하는 건 의지가 약해서일까?",
     "나는 알람을 세 개 맞춰도 못 일어나. 이건 그냥 의지가 약한 걸까?",
     ("알람", "몸", "의지")),
    ("친구랑 다툰 뒤 먼저 연락해야 할까",
     "다툰 친구에게 먼저 연락하는 게 맞을까?",
     "먼저 연락하면 내가 진 것 같아서 못 하겠더라.",
     ("연락", "관계", "자존심")),
    ("돈을 많이 버는 삶",
     "돈을 많이 버는 삶이 좋은 삶일까?",
     "나는 돈이 많으면 하고 싶은 걸 다 할 수 있으니까 좋은 삶이라고 생각해. 없는 사람은 선택지가 없잖아.",
     ("돈", "선택")),
    ("휴대폰 없는 하루",
     "휴대폰 없이 하루를 보낼 수 있을까?",
     "휴대폰 없으면 아무것도 못 해. 시간 때울 게 없어서 불안하고.",
     ("시간", "불안", "휴대폰")),
    ("AI와 공부",
     "AI에게 숙제를 맡겨도 될까?",
     "AI한테 숙제를 맡기면 내가 공부를 안 하게 되는 거니까 안 된다고 봐.",
     ("공부", "숙제", "AI")),
    ("용돈과 저축",
     "용돈을 다 써버리는 게 나쁜 걸까?",
     "용돈은 어차피 내 돈인데 왜 아껴야 하는지 모르겠어.",
     ("돈", "용돈", "저축")),
    ("좋은 삶이란",
     "행복한 삶과 성공한 삶은 같은 걸까?",
     "성공하면 행복할 거라고 다들 말하는데 나는 잘 모르겠어.",
     ("행복", "성공")),
)

print("1) 발언 분석")
r = room(CASES[0][0], CASES[0][1])
a = app.analyze_utterance(CASES[0][2])
check("근거 구절 추출", "감정이 없으니까" in a["reason"], a["reason"])
check("핵심 구절이 원문 그대로", a["quote"].replace("…", "") in CASES[0][2], a["quote"])
check("개념 추출", a["concept"] in ("감정", "AI"), a["concept"])
q = app.analyze_utterance(CASES[1][2])
check("질문 발언 인식", q["stance"] == "question", q["stance"])
e = app.analyze_utterance(CASES[2][2])
check("경험담 인식", e["stance"] in ("experience", "disagree"), e["stance"])
check("근거 구절(진 것 같아서)", "진 것 같아서" in e["reason"], e["reason"])

print("2) 모든 응답의 공통 품질")
lines_all = []
for title, question, body, words in CASES:
    r = room(title, question)
    for persona in PERSONAS:
        for kind in ("agree", "disagree"):
            line = app.build_reply(dict(r), persona, kind, body, ctx_of(r))
            tag = "%s/%s/%s" % (title[:10], persona, kind)
            lines_all.append((tag, body, line))
            check("응답 생성 " + tag, bool(line), line)
            if not line:
                continue
            check("길이 적정 " + tag, 25 <= len(line) <= 250, "%d자: %s" % (len(line), line))
            # 사람 말을 실제로 인용하는가
            frags = [f.replace("…", "") for f in quotes(line)]
            body_norm = re.sub(r"\s+", " ", body)
            check("사람 말 인용 " + tag,
                  any(f and f in body_norm for f in frags),
                  "인용 %s / 발언 %s" % (frags, body_norm))
            # 어절 중간에서 끊기지 않는가
            for f in quotes(line):
                if f.endswith("…"):
                    head = f[:-1].rstrip()
                    check("말줄임표가 어절 경계 " + tag,
                          head.split(" ")[-1] not in app._JOSA_ONLY
                          and head.split(" ")[-1] not in app._DANGLING_TAIL,
                          f)
            check("고정 문구 없음 " + tag,
                  not any(c in line for c in OLD_CANNED), line)
            # 주제·발언의 개념에서 벗어나지 않는가
            concept_words = set(words) | set(app.analyze_utterance(body)["concepts"])
            check("개념 유지 " + tag,
                  any(w in line for w in concept_words)
                  or any(x in line for x in app.analyze_utterance(body)["concepts"]),
                  "기대 %s / 응답 %s" % (concept_words, line))
            # 공감·반박 말투
            check("%s 말투 %s" % ("공감" if kind == "agree" else "반박", tag),
                  any(m in line for m in app.STANCE_MARKS[kind]), line)

print("3) 인물별로 다른 반응")
r = room(CASES[3][0], CASES[3][1])
body = CASES[3][2]
for kind in ("agree", "disagree"):
    got = [app.build_reply(dict(r), p, kind, body, ctx_of(r)) for p in PERSONAS]
    check("세 인물 응답이 모두 다름 " + kind, len(set(got)) == 3, got)
    starts = [" ".join(x.split(" ")[:3]) for x in got]
    # 셋이 같은 말로 시작하지는 않는다 (인용으로 시작하는 것은 대화에서 자연스럽다)
    check("세 인물 시작이 겹치지 않음 " + kind,
          max(starts.count(x) for x in starts) <= 2, got)

print("4) 주제를 벗어난 말은 주제로 되돌린다")
r = room("AI가 만든 그림도 예술인가", "AI가 그린 그림과 사람이 그린 그림을 같은 예술로 볼 수 있을까?")
for persona in PERSONAS:
    line = app.build_reply(dict(r), persona, "disagree", "어제 라면 먹었는데 진짜 맛있었어.", ctx_of(r))
    check("주제 복귀 " + persona, "예술" in line or "AI" in line or "그림" in line, line)

print("5) 같은 라운드에서 문장이 반복되지 않는다")
r = room(CASES[3][0], CASES[3][1])
used = set()
seq = []
for i in range(12):
    persona = PERSONAS[i % 3]
    kind = "agree" if i % 2 else "disagree"
    line = app.build_reply(dict(r), persona, kind, CASES[3][2], ctx_of(r), used)
    check("중복 없음 %d" % (i + 1), line not in used, line)
    used.add(line)
    seq.append(line)
check("12줄 중 고유 문장 10개 이상", len(set(seq)) >= 10, "%d개" % len(set(seq)))

print("6) 직전 흐름을 이어받는다")
r = room("AI가 만든 그림도 예술인가", "AI가 그린 그림과 사람이 그린 그림을 같은 예술로 볼 수 있을까?")
prev = [{"nick": "민수", "body": "AI도 사람이 시킨 대로 그린 거니까 예술이라고 봐.", "is_ai": False}]
replies = [{"nick": "지영", "kind": "disagree", "body": "근데 AI는 감정이 없잖아.", "is_ai": False}]
got = [app.build_reply(dict(r), p, "disagree", "AI는 감정이 없으니까 사람 그림이랑 같다고 볼 수 없어.",
                       ctx_of(r, prev=prev, replies=replies)) for p in PERSONAS]
check("다른 승무원 이름·발언을 이어받음",
      any(("민수" in g or "지영" in g) for g in got), got)
claim = app.build_claim(dict(r), "socrates", ctx_of(r, prev=prev))
check("AI 주장이 사람 말을 이어받음", "민수" in claim or "AI도 사람이 시킨" in claim, claim)

print("7) 주제만 있을 때 AI 주장")
r = room(CASES[7][0], CASES[7][1])
for p in PERSONAS:
    line = app.build_claim(dict(r), p, ctx_of(r, nick=""))
    check("AI 주장 생성 " + p, bool(line) and ("행복" in line or "성공" in line), line)

print()
print("검사 %d개 · 실패 %d개" % (checks[0], len(failures)))
if failures:
    print("\n실패 목록:")
    for f in failures[:40]:
        print(" -", f)
    sys.exit(1)
print("✅ 모두 통과")
