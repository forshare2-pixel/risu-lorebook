#!/usr/bin/env python3
"""내 컴퓨터의 크롬으로 작품 링크 하나를 열어 화면에 보이는 글과 그림을 저장한다.

  fetch_page.py <링크> -o 폴더     page.json, source.txt, images/ 를 만든다
  fetch_page.py --bookmarklet     설치 없이 쓰는 북마크 단추 주소를 출력한다

전용 프로필(~/.risu-lorebook/profile)을 쓰므로 로그인은 처음 한 번만 한다. 로그인이나 성인 설정이
필요한 작품이면 평범한 크롬 창을 띄운다. 거기서 로그인하고 작품이 보이면 창을 닫는다. 자동화된 창에서는
구글 같은 곳이 로그인을 막으므로 로그인은 이 창에서만 한다.
필요한 것: 크롬, pip install playwright
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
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


def chrome():
    """설치된 크롬의 실행 파일. 없으면 None."""
    places = [Path(os.environ[k]) / "Google/Chrome/Application/chrome.exe"
              for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if os.environ.get(k)]
    places.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    found = [str(p) for p in places if p.is_file()] + [p for p in map(shutil.which, ("google-chrome", "google-chrome-stable")) if p]
    return found[0] if found else None


def login(profile, url):
    """자동화 없이 크롬을 띄우고 사용자가 창을 닫을 때까지 기다린다."""
    exe = chrome()
    if not exe:
        print("로그인할 크롬을 찾지 못했습니다. 크롬을 설치하거나 --bookmarklet 방식을 쓰세요.", file=sys.stderr)
        return False
    print("크롬 창이 열렸습니다. 로그인해서 작품이 보이면 그 창을 닫아 주세요. 닫으면 이어서 읽습니다.", flush=True)
    # 뒤의 두 옵션은 playwright가 여는 크롬과 쿠키 보관 방식을 맞춘다(맥·리눅스).
    subprocess.run([exe, f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                    "--password-store=basic", "--use-mock-keychain", "--new-window", url],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def picture(data):
    """내용으로 본 그림 확장자. 원본 저장소는 형식을 octet-stream으로 보내기도 한다."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return {b"\x89PNG": ".png", b"\xff\xd8\xff": ".jpg", b"GIF8": ".gif"}.get(data[:3] if data[:3] == b"\xff\xd8\xff" else data[:4])


def visit(pw, a):
    """작품을 읽고 그림을 받는다. 가려져 있으면 None."""
    from playwright.sync_api import Error
    options = dict(user_data_dir=str(a.profile), headless=a.headless, viewport={"width": 1280, "height": 900})
    try:
        browser = pw.chromium.launch_persistent_context(channel="chrome", **options)
    except Error:
        browser = pw.chromium.launch_persistent_context(**options)
    try:
        page = browser.pages[0] if browser.pages else browser.new_page()
        page.goto(a.url, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        if gated(page):
            return None
        data = read(page)
        (a.out / "images").mkdir(parents=True, exist_ok=True)
        for n, image in enumerate(data["images"][:20], 1):
            if not image["src"].startswith("http"):
                continue
            # 화면에는 축소판이 뜬다. 주소 뒤에 원본 주소가 붙어 있으면 그것부터 받는다.
            for src in dict.fromkeys((re.sub(r"^.*?/cdn-cgi/image/[^/]+/(?=https?:)", "", image["src"]), image["src"])):
                try:
                    got = browser.request.get(src, timeout=20000)
                except Error:
                    continue
                ending = picture(got.body()) if got.ok else None
                if not ending:
                    continue
                name = f"{n:02d}{ending}"
                (a.out / "images" / name).write_bytes(got.body())
                image["file"] = f"images/{name}"
                break
        return data
    finally:
        browser.close()


def main():
    for stream in (sys.stdout, sys.stderr):     # 윈도우에서 파일로 돌리면 cp949라 그림 문자에서 멈춘다
        stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url", nargs="?")
    p.add_argument("-o", "--out", type=Path, default=Path("."))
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
    a.profile = a.profile.resolve()
    a.profile.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as pw:
            data = visit(pw, a)
        if data is None:
            if a.headless:
                print("로그인이나 성인 설정이 필요한 작품입니다. --headless 없이 다시 실행하세요.", file=sys.stderr)
                return 3
            if not login(a.profile, a.url):
                return 3
            with sync_playwright() as pw:
                data = visit(pw, a)
            if data is None:
                print("아직 작품이 가려져 있습니다. 로그인과 성인 설정을 확인하고 다시 실행하세요.", file=sys.stderr)
                return 3
    except Error as exc:
        print("브라우저를 열지 못했거나 읽는 중에 창이 닫혔습니다. 전용 크롬 창이 떠 있으면 닫고 다시 실행하세요.\n"
              + str(exc).splitlines()[0], file=sys.stderr)
        return 2
    if len(data["text"].strip()) < 20:
        print("페이지에 읽을 글이 없습니다. 링크가 맞는지, 해외 접속 차단은 아닌지 확인하세요.", file=sys.stderr)
        return 4
    (a.out / "page.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    import risu_book
    risu_book.write_source(data, a.out / "source.txt", a.me)
    print(f"{data['title']} · 글 {len(data['text'])}자 · 그림 {sum('file' in i for i in data['images'])}장 · {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
