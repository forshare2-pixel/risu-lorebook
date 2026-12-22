import copy, json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import risu_book as rb

SOURCE = """안개항에는 등대가 하나 있다. 등대지기 한솔(41)은 안개가 끼면 종을 세 번 친다.
한솔의 딸 미르는 배를 타고 나가 아직 돌아오지 않았다!

추천과 댓글 부탁드려요!"""
PLAN = {
    "title": "안개항", "mode": "faithful",
    "facts": [
        {"id": "F1", "quote": "안개항에는 등대가 하나 있다.", "terms": ["안개항"]},
        {"id": "F2", "quote": "등대지기 한솔(41)은 안개가 끼면 종을 세 번 친다.", "terms": ["한솔", "41", "세 번"]},
        {"id": "F3", "quote": "한솔의 딸 미르는 배를 타고 나가 아직 돌아오지 않았다!", "terms": ["미르"]}],
    "skipped": [{"quote": "추천과 댓글 부탁드려요!", "reason": "홍보"}],
    "entries": [
        {"name": "세계", "always": True, "facts": ["F1"], "content": "안개항. 등대는 한 채뿐이다."},
        {"name": "한솔", "keys": ["한솔", "등대지기"], "order": 500, "facts": ["F2", "F3"], "invented": ["왼쪽 무릎이 아프다."],
         "content": "[한솔 | 41세]\n안개 낀 밤이면 종을 세 번 울린다. 바다로 떠난 딸 미르를 기다린다. 왼쪽 무릎이 아프다."}],
    "card": {"name": "안개항", "first_mes": "종소리가 들린다."}}


class Check(unittest.TestCase):
    def errors(self, change=lambda p: None, source=SOURCE):
        p = copy.deepcopy(PLAN); change(p)
        return "\n".join(rb.check(p, source)[0])

    def test_good(self): self.assertEqual(self.errors(), "")
    def test_lost_sentence(self):
        def f(p): p["facts"].pop(); p["entries"][1]["facts"] = ["F2"]
        self.assertIn("빠진 문장: '한솔의 딸 미르는", self.errors(f))
        self.assertIn("빠진 문장: '추천과", self.errors(lambda p: p.update(skipped=[])))
    def test_lost_detail(self):
        def f(p): p["entries"][1]["content"] = p["entries"][1]["content"].replace("세 번", "여러 번")
        self.assertIn("'세 번'가", self.errors(f))
        self.assertIn("숫자 ['41']", self.errors(lambda p: p["facts"][1].update(terms=["한솔"])))
        self.assertIn("쓰이지 않았습니다", self.errors(lambda p: p["entries"][0].update(facts=[])))
    def test_made_up(self):
        self.assertIn("원문에 없는 인용", self.errors(lambda p: p["facts"][0].update(quote="안개항은 섬이다.", terms=[])))
        self.assertIn("invented의", self.errors(lambda p: p["entries"][1].update(invented=["눈이 파랗다."])))
        self.assertIn("없는 사실 'F9'", self.errors(lambda p: p["entries"][0].update(facts=["F1", "F9"])))
        self.assertIn("이유가 없습니다", self.errors(lambda p: p["skipped"][0].pop("reason")))
    def test_copied_sentence(self):
        def f(p): p["entries"][1]["content"] += " 딸은 배를 타고 나가 아직 돌아오지 않았다!"
        self.assertEqual(self.errors(f), "", "짧게 겹치는 것은 허용한다")
        long = "종탑 아래 묻힌 편지에는 돌아올 사람의 이름만 빼고 모든 것이 적혀 있었다."
        def g(p): p["entries"][0]["content"] += long; p["skipped"].append({"quote": long, "reason": "시험"})
        self.assertIn("그대로 옮겼습니다", self.errors(g, SOURCE + "\n" + long))
        def h(p): g(p); p["verbatim"] = True
        self.assertEqual(self.errors(h, SOURCE + "\n" + long), "")
        def r(p): g(p); p["mode"] = "remix"
        self.assertIn("그대로 옮겼습니다", self.errors(r, SOURCE + "\n" + long), "재창작도 문장은 옮기지 않는다")
    def test_greeting_counts_as_card(self):
        def f(p): p["entries"][1]["facts"] = ["F2"]; p["card"].update(facts=["F3"], alternate_greetings=["미르의 배가 보인다."])
        self.assertEqual(self.errors(f), "")
    def test_moved_lines(self):
        p = copy.deepcopy(PLAN); p["facts"].pop(); p["entries"][1]["facts"] = ["F2"]; p["card"].update(first_mes_lines="2")
        rb.fill(p, SOURCE)
        self.assertEqual(p["card"]["first_mes"], "한솔의 딸 미르는 배를 타고 나가 아직 돌아오지 않았다!")
        self.assertIn("verbatim", "\n".join(rb.check(p, SOURCE)[0]))
        p["verbatim"] = True
        self.assertEqual(rb.check(p, SOURCE)[0], [], "그대로 옮긴 줄은 빠진 문장이 아니다")
        p["card"]["first_mes_lines"] = "3-99"
        with self.assertRaises(SystemExit): rb.fill(p, SOURCE)
    def test_activation(self):
        for change, text in ((lambda p: p["entries"][1].update(keys=[]), "영영 켜지지"), (lambda p: p["entries"][1].update(keys=["솔"]), "너무 짧아"),
                             (lambda p: p["entries"][1].update(keys=["한솔,미르"]), "쉼표"), (lambda p: p.update(always_limit=5), "항상 켜지는"),
                             (lambda p: p["entries"].append({"name": "x", "keys": ["한솔"], "content": "y"}), "함께 있습니다")):
            self.assertIn(text, self.errors(change))

    def test_build(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); (d / "s.txt").write_text(SOURCE, "utf-8")
            run = lambda plan: ((d / "p.json").write_text(json.dumps(plan), "utf-8"), subprocess.run(
                [sys.executable, ROOT / "scripts/risu_book.py", "build", d / "p.json", "-o", d / "out"], capture_output=True))[1].returncode
            self.assertEqual(run(dict(PLAN, source="s.txt", facts=[])), 1)
            self.assertFalse((d / "out").exists(), "검사에 걸리면 아무것도 만들지 않는다")
            self.assertEqual(run(dict(PLAN, source="s.txt")), 0)
            book = json.loads((d / "out/안개항.lorebook.json").read_text("utf-8"))
            self.assertEqual((book["type"], book["data"][1]["key"], book["data"][0]["alwaysActive"]), ("risu", "한솔, 등대지기", True))
            card = json.loads((d / "out/안개항.card.json").read_text("utf-8"))
            self.assertEqual(card["data"]["character_book"]["entries"][1]["keys"], ["한솔", "등대지기"])
            (d / "a.webp").write_bytes(b"img")
            self.assertEqual(run(dict(PLAN, source="s.txt", card=dict(PLAN["card"], image="a.webp", emotions={"한솔": "a.webp"}))), 0)
            assets = json.loads((d / "out/안개항.card.json").read_text("utf-8"))["data"]["assets"]
            self.assertEqual([(x["type"], x["name"], x["uri"]) for x in assets],
                             [("icon", "main", "data:image/webp;base64,aW1n"), ("emotion", "한솔", "data:image/webp;base64,aW1n")])
            self.assertIn("왼쪽 무릎", (d / "out/안개항.report.md").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
