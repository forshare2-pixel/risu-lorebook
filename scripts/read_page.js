// 브라우저 도구의 eval로 실행한다. 접힌 글을 펼치고, 시작 설정과 정보·댓글 탭을 하나씩 열어
// 화면에 보이는 글·링크·그림 주소를 JSON 문자열로 돌려준다. 결과는 risu_book.py source 로 정리한다.
(async () => {
    const wait = t => new Promise(r => setTimeout(r, t));
    const root = () => document.querySelector("main") || document.body;
    const says = e => (e.innerText || e.textContent || "").trim();
    const shown = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
    const tap = e => {
        for (const n of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"])
            e.dispatchEvent(new (n[0] === "p" ? PointerEvent : MouseEvent)(n, { bubbles: true, cancelable: true, button: 0, pointerType: "mouse" }));
    };
    const escape = () => (document.activeElement || document.body).dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    const until = async (test, ms = 4000) => { for (let t = 0; t < ms && !test(); t += 200) await wait(200); return test(); };

    let opened = 0;
    async function expand() {
        const more = /^(상세 정보 )?(더 ?보기|펼치기|show more|read more|see more)$/i;
        for (let i = 0; i < 6; i++) {
            const next = [...root().querySelectorAll("button,[role=button],summary")].filter(b => more.test(says(b)) && !b.dataset.risuRead);
            if (!next.length) return;
            for (const b of next) { b.dataset.risuRead = "1"; b.click(); opened++; await wait(250); }
        }
    }
    const press = e => { e.focus(); e.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true, cancelable: true })); };
    const tabNamed = p => [...root().querySelectorAll("[role=tab]")].find(e => shown(e) && p.test(says(e)));
    async function show(t) {
        tap(t);
        await until(() => t.getAttribute("aria-selected") === "true", 1500);
        await wait(1200);
        await expand();
    }
    window.scrollTo(0, document.body.scrollHeight);
    await wait(700);
    const preview = tabNamed(/^(미리보기|preview)$/i);
    if (preview) await show(preview);
    await expand();
    const text = root().innerText;

    // 시작 설정: 고르는 단추를 열어 이름을 모으고 하나씩 고른다. 화면의 이름이 실제로 바뀐 것만 읽은 것으로 친다.
    const starts = [];
    const trigger = () => {
        const label = [...root().querySelectorAll("*")].filter(e => !e.children.length && e.textContent.trim() === "시작 설정").pop();
        for (let n = label, i = 0; n && i < 5; n = n.parentElement, i++) {
            const b = n.matches("button,[role=combobox]") ? n : n.querySelector("[role=combobox],button[aria-haspopup]");
            if (b) return b;
        }
    };
    const choices = () => [...document.querySelectorAll("[role=option],[role=menuitem],[role=menuitemradio],[role=dialog] [role=radio]")]
        .map(e => ({ e, name: says(e.closest("label") || e).split("\n")[0] })).filter(c => c.name && shown(c.e.closest("label") || c.e));
    async function open() {
        const b = trigger();
        if (!b) return [];
        for (const go of b.matches("[role=combobox]") ? [press, tap] : [x => x.click(), tap]) {
            go(b);
            if (await until(() => choices().length, 2000)) break;
        }
        await wait(300);
        return choices();
    }
    async function close() {
        for (let i = 0; i < 2 && choices().length; i++) {
            const x = document.querySelector("[role=dialog] [aria-label=닫기],[role=dialog] [aria-label=Close]");
            if (x) x.click(); else escape();
            await until(() => !choices().length, 1500);
        }
    }
    const names = (await open()).map(c => c.name);
    await close();
    const picked = name => (trigger()?.textContent || "").replace("시작 설정", "").trim() === name;
    for (let i = 0; i < names.length && i < 20; i++) {
        for (const pick of [press, e => e.click(), tap]) {
            if (picked(names[i])) break;
            const c = (await open())[i];
            if (!c) break;
            pick(c.e);
            await wait(300);
            const ok = [...document.querySelectorAll("[role=dialog] button")].find(b => shown(b) && /^(선택|확인|적용)$/.test(says(b)));
            if (ok) ok.click();
            await until(() => picked(names[i]), 2500);
            await close();
        }
        await wait(1200);
        await expand();
        const now = root().innerText;
        const failed = !picked(names[i]) || starts.some(s => s.text.replace(s.name, "") === now.replace(names[i], ""));
        starts.push(failed ? { name: names[i], failed, text: "" } : { name: names[i], text: now });
    }

    // 그림은 댓글 탭을 열기 전에 모은다. 뒤에 모으면 댓글 쓴 사람들의 프로필 사진이 섞인다.
    // 한 화면에 이어지는 추천작과 댓글 목록부터도 작품 그림이 아니다.
    const rest = [...root().querySelectorAll("*")].find(e => !e.children.length && shown(e) && !e.closest("[role=tab]") && /^(추천 캐릭터|이 스토리와 비슷해요|댓글)$/.test(says(e)));
    const images = [...root().querySelectorAll("img")].filter(i => i.naturalWidth >= 200 && shown(i) && i.alt !== "avatar")
        .filter(i => !rest || rest.compareDocumentPosition(i) & Node.DOCUMENT_POSITION_PRECEDING)
        .map(i => ({ src: i.currentSrc || i.src, w: i.naturalWidth, h: i.naturalHeight, alt: i.alt }))
        .filter((i, k, list) => list.findIndex(j => j.src === i.src) === k);

    // 작품 안의 정보·댓글 탭
    const tabs = [], wanted = /^(정보|상세|상세 ?정보|소개|댓글|about|info|details|comments?)( ?[\d,.]+)?$/i;
    for (const name of [...root().querySelectorAll("[role=tab]")].filter(shown).map(says).filter(n => wanted.test(n))) {
        const t = [...root().querySelectorAll("[role=tab]")].find(e => shown(e) && says(e) === name);
        if (!t) continue;
        await show(t);
        const panel = document.getElementById(t.getAttribute("aria-controls") || "") || [...root().querySelectorAll("[role=tabpanel]")].filter(shown)[0];
        tabs.push({ name, text: (panel || root()).innerText });
    }

    // 제작자가 쓴 댓글만 고른다. 이름표 다음부터 좋아요·답글 수가 나오기 전까지다.
    const comments = [], number = /^[\d,.]+[KM만천]?$/;
    for (const part of [text, ...tabs.map(t => t.text)]) {
        const L = part.split("\n").map(s => s.trim()).filter(Boolean);
        L.forEach((l, i) => {
            if (!/^(제작자|크리에이터|creator)$/i.test(l)) return;
            let end = i + 1;
            while (end < L.length && !(number.test(L[end]) && (end + 1 >= L.length || number.test(L[end + 1])))) end++;
            const body = L.slice(i + 1, end).filter((s, k) => k > 3 || !/^(\d{2,4}\.\d\d?\.\d\d?|수정됨|.{1,8} 전)$/.test(s)).join("\n");
            if (body && !comments.includes(body)) comments.push(body);
        });
    }
    const lines = text.split("\n").map(s => s.trim()).filter(Boolean), at = lines.indexOf("대화 프로필");
    return JSON.stringify({
        url: location.href, title: document.title, opened, text, starts, tabs, comments,
        me: at >= 0 ? lines[at + 1] : "",
        links: [...new Set([...root().querySelectorAll("a[href^=http]")].map(a => a.href))],
        images
    });
})()
