"""read_page.js를 진짜 브라우저의 시험 페이지에서 돌린다. playwright가 없으면 건너뛴다."""
import json, unittest
from pathlib import Path
try:
    from playwright.sync_api import sync_playwright
except ImportError:
    raise unittest.SkipTest("playwright 없음") if __name__ != "__main__" else SystemExit("playwright가 없어 건너뜁니다.")
READER = (Path(__file__).resolve().parents[1] / "scripts/read_page.js").read_text("utf-8").strip()
SCENES = {"첫날": "종이 울린다", "한 달 뒤": "배가 돌아왔다"}
BASE = """<meta charset=utf-8><title>안개항 | 어떤챗</title><main><h1>안개항</h1><p id=more>소개</p>
<button onclick="more.append(' 숨은 설정');this.remove()">더보기</button><div id=pick></div><p id=scene>종이 울린다</p>
<div role=tablist><button role=tab aria-selected=true aria-controls=p1>미리보기</button><button role=tab aria-selected=false aria-controls=p2>댓글</button></div>
<img alt=표지 src='data:image/svg+xml,%%3Csvg xmlns=%%22http://www.w3.org/2000/svg%%22 width=%%22300%%22 height=%%22300%%22/%%3E'><div role=tabpanel id=p1>미리</div><div role=tabpanel id=p2 hidden>댓글<br>2건<br>작가<br>제작자<br>2024.12.30<br>명령어 !종<br>3<br>1<br>독자<br>궁극의 팬<br>남의 댓글<br>1<br>1<img alt=독자 src='data:image/svg+xml,%%3Csvg xmlns=%%22http://www.w3.org/2000/svg%%22 width=%%22300%%22 height=%%22300%%22/%%3E%%20'></div><h3>추천 캐릭터</h3><img alt=추천작 src='data:image/svg+xml,%%3Csvg xmlns=%%22http://www.w3.org/2000/svg%%22 width=%%22300%%22 height=%%22300%%22/%%3E%%20%%20'></main>
<script>const S=%s;let at='첫날';function set(n){at=n;scene.textContent=S[n];draw()}
document.querySelectorAll('[role=tab]').forEach(t=>t.onclick=()=>{document.querySelectorAll('[role=tab]').forEach(x=>{const on=x===t;x.setAttribute('aria-selected',on);document.getElementById(x.getAttribute('aria-controls')).hidden=!on})});</script>""" % json.dumps(SCENES, ensure_ascii=False)
# 키보드로만 고를 수 있는 목록. stuck이면 골라도 바뀌지 않는다.
LIST = """<script>function draw(){pick.innerHTML='<span>시작 설정</span><div role=combobox tabindex=0>'+at+'</div>';const b=pick.lastChild;
b.onkeydown=e=>{if(e.key!=='Enter')return;document.getElementById('l')?.remove();const l=document.createElement('div');l.id='l';for(const n in S){const o=document.createElement('div');o.setAttribute('role','option');o.tabIndex=0;o.textContent=n;
o.onkeydown=e=>{if(e.key==='Enter'){l.remove();if(!STUCK)set(n)}else if(e.key==='Escape')l.remove()};l.append(o)}document.body.append(l);addEventListener('keydown',e=>{if(e.key==='Escape')l.remove()})}}draw()</script>"""
# 창에서 고르고 '선택'을 눌러야 바뀐다.
DIALOG = """<script>function draw(){pick.innerHTML='<button><span>시작 설정</span><span>'+at+'</span></button>';pick.firstChild.onclick=()=>{document.querySelector('[role=dialog]')?.remove();const d=document.createElement('div');d.setAttribute('role','dialog');let c=at;
for(const n in S){const l=document.createElement('label');const r=document.createElement('button');r.setAttribute('role','radio');r.textContent='';r.onclick=()=>c=n;l.append(r,n);d.append(l)}
const x=document.createElement('button');x.setAttribute('aria-label','닫기');x.onclick=()=>d.remove();const k=document.createElement('button');k.textContent='선택';k.onclick=()=>{d.remove();set(c)};d.append(x,k);document.body.append(d)}}draw()</script>"""


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start(); cls.browser = cls.pw.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close(); cls.pw.stop()

    def read(self, extra):
        page = self.browser.new_page(); page.set_content(BASE + extra)
        try: return json.loads(page.evaluate("() => " + READER))
        finally: page.close()

    def test_both_menus(self):
        for name, extra in (("list", LIST.replace("STUCK", "false")), ("dialog", DIALOG)):
            with self.subTest(name):
                d = self.read(extra)
                self.assertEqual([s["name"] for s in d["starts"]], list(SCENES))
                for s in d["starts"]:
                    self.assertNotIn("failed", s)
                    self.assertIn(SCENES[s["name"]], s["text"])
                self.assertIn("숨은 설정", d["text"])
                self.assertEqual([i["alt"] for i in d["images"]], ["표지"], "댓글 쓴 사람의 그림은 빼고")
                self.assertEqual(d["comments"], ["명령어 !종"], "제작자 댓글만 고른다")

    def test_choice_that_does_not_apply(self):
        d = self.read(LIST.replace("STUCK", "true"))
        self.assertEqual([(s["name"], s.get("failed", False)) for s in d["starts"]], [("첫날", False), ("한 달 뒤", True)])


if __name__ == "__main__":
    unittest.main()
