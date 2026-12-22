#!/usr/bin/env python3
"""설계 파일(plan.json)을 검사하고 RisuAI 로어북·캐릭터 카드로 만든다. 표준 라이브러리만 쓴다.

  risu_book.py check plan.json              오류가 있으면 종료 코드 1
  risu_book.py build plan.json -o 결과폴더   검사를 통과해야 파일을 만든다
"""
import argparse
import base64
import json
import mimetypes
import re
import sys
from pathlib import Path

COPY_RUN = 25        # 원문과 이만큼(공백 제외) 연속으로 같으면 문장을 옮겨 적은 것으로 본다
COVERED = 0.6        # 원문 문장의 이 비율 이상이 사실이나 제외 목록에 들어 있어야 한다
ALWAYS_LIMIT = 1500  # 항상 켜지는 항목의 글자 수 합
ENTRY_LIMIT = 900
CARD_TEXT = ("description", "personality", "scenario", "first_mes", "mes_example")
IMAGE_LIMIT = 30 * 1024 * 1024


def squash(text):
    return re.sub(r"\s+", "", text)


def spans(needle, hay):
    at = hay.find(needle)
    while needle and at >= 0:
        yield at, at + len(needle)
        at = hay.find(needle, at + 1)


def fill(plan, source):
    """first_mes_lines, alternate_lines에 적힌 원문 줄(1부터, 양 끝 포함)을 카드에 그대로 넣는다."""
    card, lines = plan.get("card") or {}, source.split("\n")

    def take(span):
        a, b = (int(x) for x in str(span).split("-")) if "-" in str(span) else (int(span),) * 2
        if not 1 <= a <= b <= len(lines):
            raise SystemExit(f"오류: 원문에 없는 줄입니다: {span}")
        return "\n\n".join(x.strip() for x in lines[a - 1:b] if x.strip())
    moved = []
    if card.get("first_mes_lines"):
        card["first_mes"] = take(card["first_mes_lines"])
        moved.append(card["first_mes"])
    if card.get("alternate_lines"):
        rest = [take(x) for x in card["alternate_lines"]]
        card["alternate_greetings"] = card.get("alternate_greetings", []) + rest
        moved += rest
    plan["_moved"] = moved


def check(plan, source):
    """(오류, 경고, 덮지 못한 원문 문장)"""
    bad, warn = [], []
    mode = plan.get("mode")
    if mode not in ("faithful", "remix"):
        return ["mode는 faithful 또는 remix여야 합니다."], [], []
    entries = plan.get("entries") or []
    card = plan.get("card") or {}
    if not entries:
        bad.append("entries가 비어 있습니다.")

    # ---- Risu에서 제대로 켜지는가
    owner = {}
    for i, e in enumerate(entries):
        name = e.get("name") or f"#{i + 1}"
        text = e.get("content", "").strip()
        keys = e.get("keys", [])
        if not text:
            bad.append(f"[{name}] 내용이 없습니다.")
        if not keys and not e.get("always"):
            bad.append(f"[{name}] 키도 없고 always도 아니라 영영 켜지지 않습니다.")
        if e.get("always") and keys:
            warn.append(f"[{name}] always 항목의 키는 쓰이지 않습니다.")
        for k in keys + e.get("secondary", []):
            if "," in k:
                bad.append(f"[{name}] 키 '{k}'에 쉼표가 있습니다. Risu는 쉼표로 키를 나눕니다.")
            if len(k.strip()) < 2:
                bad.append(f"[{name}] 키 '{k}'가 너무 짧아 엉뚱한 말에 걸립니다.")
        for k in keys:
            if k in owner:
                bad.append(f"키 '{k}'가 [{owner[k]}]와 [{name}]에 함께 있습니다.")
            owner[k] = name
        if len(text) > ENTRY_LIMIT:
            warn.append(f"[{name}] {len(text)}자입니다. {ENTRY_LIMIT}자 안쪽으로 나누는 편이 좋습니다.")
        if text.count("{{") != text.count("}}"):
            bad.append(f"[{name}] 중괄호 짝이 맞지 않습니다.")
    for k, name in owner.items():
        for other, where in owner.items():
            if k != other and k in other and name != where:
                warn.append(f"키 '{k}'[{name}]는 '{other}'[{where}]가 나올 때도 켜집니다.")
    always = sum(len(e.get("content", "")) for e in entries if e.get("always"))
    if always > plan.get("always_limit", ALWAYS_LIMIT):
        bad.append(f"항상 켜지는 분량이 {always}자입니다. 매 대화에 들어가므로 줄이세요.")
    if card and not (card.get("name") and card.get("first_mes")):
        bad.append("card에는 name과 first_mes가 필요합니다.")

    bodies = {e.get("name"): e.get("content", "") for e in entries}
    moved = plan.get("_moved", [])
    if moved and not plan.get("verbatim"):
        bad.append("원문 줄을 그대로 옮기려면 verbatim: true가 필요합니다.")
    bodies["card"] = "\n".join([str(card.get(k, "")) for k in CARD_TEXT] + card.get("alternate_greetings", []) + card.get("tags", []))
    for e in entries:
        for line in e.get("invented", []):
            if squash(line) not in squash(e.get("content", "")):
                bad.append(f"[{e.get('name')}] invented의 '{line[:30]}'가 내용에 없습니다.")

    flat = squash(source)
    facts = plan.get("facts") or []
    terms = sorted({squash(t) for f in facts for t in f.get("terms", [])}, key=len, reverse=True)

    # ---- 문장을 옮겨 적지 않았는가
    if flat and not plan.get("verbatim"):
        for name, body in bodies.items():
            text = squash(body)
            for t in terms:
                text = text.replace(t, "\0")
            for i in range(len(text) - COPY_RUN + 1):
                run = text[i:i + COPY_RUN]
                if "\0" not in run and run in flat:
                    bad.append(f"[{name}] 원문 문장을 그대로 옮겼습니다: '{run}'")
                    break

    if mode == "remix":
        return bad, warn, []

    # ---- 디테일이 남았는가
    if not flat:
        return bad + ["faithful 모드에는 원문(source)이 필요합니다."], warn, []
    used, seen = {}, set()
    for e in entries:
        for f in e.get("facts", []):
            used.setdefault(f, []).append(e.get("name"))
    for f in card.get("facts", []):
        used.setdefault(f, []).append("card")
    covered = bytearray(len(flat))
    for text in moved:
        for a, b in spans(squash(text), flat):
            covered[a:b] = b"\1" * (b - a)
    for f in facts:
        fid, quote = f.get("id"), squash(f.get("quote", ""))
        if not fid or fid in seen:
            bad.append(f"사실 id '{fid}'가 비었거나 겹칩니다.")
        seen.add(fid)
        found = list(spans(quote, flat))
        if not found:
            bad.append(f"{fid}: 원문에 없는 인용입니다: '{f.get('quote', '')[:40]}'")
        for a, b in found:
            covered[a:b] = b"\1" * (b - a)
        if fid not in used:
            bad.append(f"{fid}: 어느 항목에도 쓰이지 않았습니다: '{f.get('quote', '')[:40]}'")
            continue
        text = squash("\n".join(bodies.get(n) or "" for n in used[fid]))
        for t in f.get("terms", []):
            if squash(t) not in quote:
                bad.append(f"{fid}: '{t}'가 인용에 없습니다.")
            elif squash(t) not in text:
                bad.append(f"{fid}: '{t}'가 {used[fid]}에서 빠졌습니다.")
        missing = [n for n in re.findall(r"\d+", f.get("quote", "")) if not any(n in t for t in f.get("terms", []))]
        if missing:
            bad.append(f"{fid}: 인용의 숫자 {missing}를 terms에 넣으세요.")
    for f in sorted(set(used) - seen):
        bad.append(f"없는 사실 '{f}'를 가리키는 항목이 있습니다: {used[f]}")
    for s in plan.get("skipped") or []:
        if not s.get("reason"):
            bad.append(f"제외한 원문에 이유가 없습니다: '{s.get('quote', '')[:40]}'")
        for a, b in spans(squash(s.get("quote", "")), flat):
            covered[a:b] = b"\1" * (b - a)
    left, at = [], 0
    for unit in re.split(r"(?<=[.!?。…])\s+|\n+", source):
        size = len(squash(unit))
        if size and re.search(r"\w", unit) and sum(covered[at:at + size]) < size * COVERED:
            left.append(unit.strip())
        at += size
    bad += [f"원문에서 빠진 문장: '{u[:60]}'" for u in left]
    return bad, warn, left


def lorebook(plan):
    return {"type": "risu", "ver": 1, "data": [{
        "key": ", ".join(k.strip() for k in e.get("keys", [])),
        "secondkey": ", ".join(k.strip() for k in e.get("secondary", [])),
        "insertorder": e.get("order", 100), "comment": e["name"], "content": e["content"].strip(),
        "mode": "normal", "alwaysActive": bool(e.get("always")), "selective": bool(e.get("secondary")),
    } for e in plan["entries"]]}


def pictures(c, base):
    """Risu는 카드 JSON 안의 data URI를 읽는다. 대표 그림은 icon/main, 표정·인물 그림은 emotion."""
    out = []
    for kind, name, path in [("icon", "main", c.get("image"))] + [("emotion", n, p) for n, p in (c.get("emotions") or {}).items()]:
        if path:
            data, mime = (base / path).read_bytes(), mimetypes.guess_type(path)[0] or ""
            if not mime.startswith("image/") or len(data) > IMAGE_LIMIT:
                raise SystemExit(f"오류: 그림으로 쓸 수 없습니다: {path}")
            out.append({"type": kind, "name": name, "ext": mime[6:], "uri": f"data:{mime};base64,{base64.b64encode(data).decode()}"})
    return out


def card(plan, base=Path(".")):
    c = plan["card"]
    text = {k: c.get(k, "") for k in CARD_TEXT}
    return {"spec": "chara_card_v3", "spec_version": "3.0", "data": {
        "name": c["name"], **text, "creator_notes": c.get("creator_notes", ""),
        "system_prompt": "", "post_history_instructions": "",
        "alternate_greetings": c.get("alternate_greetings", []), "group_only_greetings": [],
        "tags": c.get("tags", []), "creator": c.get("creator", ""), "character_version": "1", "extensions": {},
        "assets": pictures(c, base),
        "character_book": {"extensions": {}, "entries": [{
            "keys": [k.strip() for k in e.get("keys", [])], "secondary_keys": [k.strip() for k in e.get("secondary", [])],
            "selective": bool(e.get("secondary")), "content": e["content"].strip(), "extensions": {}, "enabled": True,
            "insertion_order": e.get("order", 100), "constant": bool(e.get("always")), "use_regex": False,
            "name": e["name"], "comment": e["name"], "case_sensitive": False,
        } for e in plan["entries"]]}}}


def report(plan, warn):
    rows = [f"# {plan['title']}", "", f"- 방식: {'충실' if plan['mode'] == 'faithful' else '재창작'}",
            f"- 항목 {len(plan['entries'])}개, 항상 켜짐 {sum(len(e['content']) for e in plan['entries'] if e.get('always'))}자"]
    if plan.get("credit"):
        rows.append(f"- 원작: {plan['credit']}")
    if plan.get("verbatim"):
        rows.append("- 원문을 그대로 옮긴 부분이 있습니다. 혼자 쓰는 용도이며 공유·배포하려면 작가의 허락이 필요합니다.")
    made = [(e["name"], x) for e in plan["entries"] for x in e.get("invented", [])]
    rows += ["", "## 원문에 없어 새로 채운 설정", ""] + ([f"- **{n}**: {x}" for n, x in made] or ["- 없음"])
    if plan["mode"] == "faithful":
        where = {}
        for e in plan["entries"] + [dict(plan.get("card") or {}, name="카드")]:
            for f in e.get("facts", []):
                where.setdefault(f, []).append(e["name"])
        rows += ["", "## 원문 → 항목", ""] + [f"- {f['quote'].strip()} → {', '.join(where[f['id']])}" for f in plan["facts"]]
        rows += ["", "## 옮기지 않은 원문", ""] + ([f"- {s['quote'].strip()} ({s['reason']})" for s in plan.get("skipped") or []] or ["- 없음"])
    if warn:
        rows += ["", "## 경고", ""] + [f"- {w}" for w in warn]
    return "\n".join(rows) + "\n"


mimetypes.add_type("image/webp", ".webp")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("check", "build"))
    p.add_argument("plan", type=Path)
    p.add_argument("-o", "--out", type=Path, default=Path("."))
    a = p.parse_args()
    plan = json.loads(a.plan.read_text("utf-8"))
    source = (a.plan.parent / plan["source"]).read_text("utf-8") if plan.get("source") else ""
    fill(plan, source)
    bad, warn, _ = check(plan, source)
    if not plan.get("title"):
        bad.append("title이 없습니다.")
    for w in warn:
        print("경고:", w)
    for b in bad:
        print("오류:", b)
    if bad:
        print(f"오류 {len(bad)}개")
        return 1
    print(f"통과: 항목 {len(plan['entries'])}개, 사실 {len(plan.get('facts') or [])}개")
    if a.command == "build":
        a.out.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", plan["title"]).strip(" .") or "lorebook"
        files = {f"{stem}.lorebook.json": lorebook(plan)}
        if plan.get("card"):
            files[f"{stem}.card.json"] = card(plan, a.plan.parent)
        for name, data in files.items():
            (a.out / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
        (a.out / f"{stem}.report.md").write_text(report(plan, warn), "utf-8")
        print("\n".join(str(a.out / n) for n in [*files, f"{stem}.report.md"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
