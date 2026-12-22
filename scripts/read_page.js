// 브라우저 도구의 eval로 실행한다. 접힌 글을 펼치고 화면에 보이는 글·링크·그림 주소를 JSON 문자열로 돌려준다.
(async () => {
    const wait = t => new Promise(r => setTimeout(r, t));
    const more = /^(상세 정보 )?(더 ?보기|펼치기|show more|read more|see more)$/i;
    let opened = 0;
    for (let i = 0; i < 8; i++) {
        window.scrollTo(0, document.body.scrollHeight);
        await wait(500);
        const next = [...document.querySelectorAll("button,[role=button],summary")]
            .filter(b => more.test((b.innerText || "").trim()) && !b.dataset.risuRead);
        if (!next.length) break;
        for (const b of next) { b.dataset.risuRead = "1"; b.click(); opened++; await wait(300); }
    }
    return JSON.stringify({
        url: location.href, title: document.title, opened,
        text: document.body.innerText,
        tabs: [...document.querySelectorAll("[role=tab],[role=combobox]")].map(e => e.innerText.trim()).filter(Boolean),
        links: [...new Set([...document.querySelectorAll("a[href^=http]")].map(a => a.href))],
        images: [...document.querySelectorAll("img")].filter(i => i.naturalWidth >= 200)
            .map(i => ({ src: i.currentSrc || i.src, w: i.naturalWidth, h: i.naturalHeight, alt: i.alt }))
    });
})()
