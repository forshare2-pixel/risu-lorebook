# plan.json

```json
{
  "title": "안개항",
  "mode": "faithful",
  "source": "source.txt",
  "credit": "원작 제목 (작가)",
  "facts": [
    {"id": "F1", "quote": "등대지기 한솔(41)은 종을 세 번 친다.", "terms": ["한솔", "41", "세 번"]}
  ],
  "skipped": [
    {"quote": "댓글과 추천 부탁드려요!", "reason": "홍보"}
  ],
  "card": {
    "name": "안개항",
    "description": "…",
    "scenario": "…",
    "first_mes": "…",
    "alternate_greetings": ["…"],
    "tags": ["항구"],
    "image": "images/main.webp",
    "emotions": {"한솔": "images/hansol.webp"},
    "facts": []
  },
  "entries": [
    {
      "name": "한솔",
      "keys": ["한솔", "등대지기"],
      "order": 500,
      "facts": ["F1"],
      "invented": ["비가 오면 왼쪽 무릎을 짚는다."],
      "content": "[한솔 | 41세 | 등대지기]\n안개가 짙어지면 종을 세 번 울린다. 비가 오면 왼쪽 무릎을 짚는다."
    }
  ]
}
```

| 칸 | 뜻 |
|---|---|
| `always` | 키 없이 매 대화에 들어간다. 합쳐서 1,500자까지(`always_limit`로 바꿈) |
| `keys` | 최근 대화에 이 글자가 나오면 켜진다. 두 글자 이상, 쉼표 없이, 항목끼리 겹치지 않게 |
| `secondary` | 적으면 `keys`와 이쪽이 모두 나와야 켜진다 |
| `order` | 클수록 우선한다. 세계 규칙 900, 인물 500, 장소 400, 사건 300 정도 |
| `card` | 빼면 로어북만 만든다. `facts`에 카드 본문이 담은 사실의 id를 적는다 |
| `image`, `emotions` | 대표 그림과 이름 붙은 인물 그림. plan.json 기준 경로이며 카드 파일 안에 들어간다 |
| `verbatim` | 문장 복사 검사를 끈다. 혼자 쓰는 용도, 본인 작품, 허락받은 경우. 보고서에 공유 금지 안내가 붙는다 |
| `first_mes_lines`, `alternate_lines` | `"9-25"`처럼 `source.txt`의 줄 번호를 적으면 그 부분이 글자 그대로 첫 메시지가 된다. `verbatim`과 함께 쓴다 |

재창작이면 `facts`와 `skipped`를 뺀다. 원문이 있으면 `source`는 남겨 두어 문장 복사 검사를 받는다.

결과 파일: `<제목>.lorebook.json`(Risu 로어북 가져오기), `<제목>.card.json`(캐릭터 가져오기, 로어북 포함), `<제목>.report.md`(원문이 어디로 갔는지, 새로 채운 설정).
