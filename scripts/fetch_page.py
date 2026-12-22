#!/usr/bin/env python3
"""내 컴퓨터의 크롬으로 작품 링크 하나를 열어 화면에 보이는 글과 그림을 저장한다.

  fetch_page.py <링크> -o 폴더     page.json, source.txt, images/ 를 만든다
  fetch_page.py --bookmarklet     설치 없이 쓰는 북마크 단추 주소를 출력한다

전용 프로필(~/.risu-lorebook/profile)을 쓰므로 로그인은 처음 한 번만 한다. 로그인이나 성인 설정이
필요한 작품이면 창을 띄운 채 기다린다. 필요한 것: pip install playwright, 그리고 크롬(없으면 playwright install chromium).
"""
import argparse
import json
import mimetypes
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

READER = Path(__file__).with_name("read_page.js").read_text("utf-8").strip()
GATE = re.compile(r"세이프티 필터가 적용된|세이프티 필터 적용 스토리|성인 인증이 필요해요|로그인이 필요|로그인 후 이용|sign in to continue|log in to continue", re.I)


def bookmarklet():
    save = ("(async()=>{const s=await " + READER + ";const a=document.createElement('a');"
            "a.href=URL.createObjectURL(new Blob([s],{type:'application/json'}));"
            "a.download=(document.title.replace(/[\\\\/:*?\"<>|]/g,'_').slice(0,80)||'page')+'.json';a.click()})()")
    return "javascript:" + quote(save, safe="")


def read(page):
    return json.loads(page.evaluate("() => " + READER.rstrip(";")))


def gated(page):
    return bool(GATE.search(page.title() + "\n" + page.inner_text("body")[:3000]))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url", nargs="?")
    p.add_argument("-o", "--out", type=Path, default=Path("."))
    p.add_argument("--wait", type=int, default=300, help="로그인을 기다리는 초")
    p.add_argument("--profile", type=Path, default=Path.home() / ".risu-lorebook" / "profile")
    p.add_argument("--me", help="화면에 찍히는 내 이름. {{user}}로 되돌린다")
    p.add_argument("--headless", action="store_true", help="창 없이. 이미 로그인했거나 로그인이 필요 없을 때")
    p.add_argument("--bookmarklet", action="store_true")
    a = p.parse_args()
    if a.bookmarklet:
        print(bookmarklet())
        return 0
    if not a.url or not re.match(r"https?://", a.url):
        p.error("링크를 하나 주세요.")
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        print("playwright가 없습니다: pip install playwright", file=sys.stderr)
        return 2
    with sync_playwright() as pw:
        a.profile.mkdir(parents=True, exist_ok=True)
        options = dict(user_data_dir=str(a.profile), headless=a.headless, viewport={"width": 1280, "height": 900})
        try:
            browser = pw.chromium.launch_persistent_context(channel="chrome", **options)
        except Error:
            try:
                browser = pw.chromium.launch_persistent_context(**options)
            except Error as exc:
                print("브라우저를 열지 못했습니다. 크롬을 설치하거나 playwright install chromium 을 실행하세요.\n" + str(exc).splitlines()[0], file=sys.stderr)
                return 2
        try:
            page = browser.pages[0] if browser.pages else browser.new_page()
            page.goto(a.url, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            if gated(page):
                if a.headless:
                    print("로그인이나 성인 설정이 필요한 작품입니다. --headless 없이 다시 실행하세요.", file=sys.stderr)
                    return 3
                print(f"열린 창에서 로그인하고 작품이 보이게 해 주세요. {a.wait}초까지 기다립니다.", flush=True)
                end = time.time() + a.wait
                while gated(page) or page.url.split("?")[0] != a.url.split("?")[0]:
                    if time.time() > end:
                        print("작품이 열리지 않아 멈췄습니다.", file=sys.stderr)
                        return 3
                    page.wait_for_timeout(3000)
                page.wait_for_timeout(3000)
            data = read(page)
            (a.out / "images").mkdir(parents=True, exist_ok=True)
            for n, image in enumerate(data["images"][:20], 1):
                if not image["src"].startswith("http"):
                    continue
                try:
                    got = browser.request.get(image["src"], timeout=20000)
                except Error:
                    continue
                kind = got.headers.get("content-type", "").split(";")[0]
                if got.ok and kind.startswith("image/"):
                    name = f"{n:02d}{mimetypes.guess_extension(kind) or '.webp'}"
                    (a.out / "images" / name).write_bytes(got.body())
                    image["file"] = f"images/{name}"
        finally:
            browser.close()
    (a.out / "page.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    import risu_book
    risu_book.write_source(data, a.out / "source.txt", a.me)
    print(f"{data['title']} · 글 {len(data['text'])}자 · 그림 {sum('file' in i for i in data['images'])}장 · {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
