// Injected by the test runner only, in a second extension on an offline page.
(async () => {
    const result = document.body.appendChild(document.createElement("output"));
    result.style.cssText = "position:fixed;inset:0;z-index:99;padding:30px;background:#c00;color:white";
    const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
    const check = (ok, detail) => { if (!ok) throw new Error(detail); };
    const skipped = "[data-lb-skipped]";
    const toggle = () => document.dispatchEvent(new KeyboardEvent("keydown",
        {code: "KeyV", altKey: true, shiftKey: true}));
    try {
        const main = document.body.appendChild(document.createElement("main"));
        main.style.cssText = "height:200px;overflow:auto";
        const messages = Array.from({length: 300}, (_, i) => {
            const el = main.appendChild(document.createElement("section"));
            el.dataset.testid = "conversation-turn-" + i;
            el.style.cssText = "border:1px solid black;padding:12px";
            el.innerHTML = '<div data-message-author-role="assistant"><p>msg ' + i +
                '</p><pre><code>hello</code></pre></div>';
            return el;
        });
        const last = messages[299];
        const initial = main.scrollHeight;
        await wait(550);
        const count = () => main.querySelectorAll("section" + skipped).length;
        const status = () => document.querySelector("[data-lb-status]")?.textContent;
        if (location.pathname === "/disabled") {
            check(!count() && !status() && !main.querySelector("[data-lb-turn]"), "disabled");
        } else {
            check(count() >= 295 && last.firstChild.offsetHeight === 0, "initial skip " + count());
            check(status()?.includes(count() + " dari 300"), "initial status " + status());
            check(main.scrollHeight === initial, "initial scroll height");
            main.scrollTop = initial;
            await wait(300);
            check(last.firstChild.offsetHeight > 0 && messages[0].firstChild.offsetHeight === 0, "end");
            main.scrollTop = initial / 2;
            await wait(300);
            check(messages[150].firstChild.offsetHeight > 0 && main.scrollHeight === initial, "middle");
            main.scrollTop = 0;
            await wait(300);
            check(messages[0].firstChild.offsetHeight > 0 && count() >= 295, "back to top");
            check(messages.every((m, i) => m === main.children[i]), "node identity");
            const text = last.querySelector("p").firstChild;
            for (let i = 0; i < 100; i++) text.appendData(" token");
            await wait(200);
            check(last.firstChild.offsetHeight === 0 && main.scrollHeight === initial, "hidden stream");
            toggle();
            check(!main.querySelector(skipped) && last.firstChild.offsetHeight > 0, "pause");
            check(status()?.includes("dijeda"), "paused status");
            check(text.data === "msg 299" + " token".repeat(100), "stream text");
            toggle();
            await wait(300);
            check(count() >= 295, "resume");
            check(status()?.includes(count() + " dari 300"), "resumed status");
            main.innerHTML = '<article data-turn="assistant"><p>margin</p><div style="height:520px"></div>' +
                '<table><tr><td>cell</td></tr></table><pre><code>code</code></pre>' +
                '<div class="katex-display"><span>formula</span></div></article>';
            await wait(350);
            check(!last.matches("[data-lb-turn]") && !last.matches(skipped) &&
                !last.style.getPropertyValue("--lb-box-height"), "removed thread cleanup");
            const blocks = [...main.querySelectorAll("table, pre, .katex-display")];
            const size = main.scrollHeight;
            check(blocks.every(b => b.matches(skipped) && !b.firstChild.offsetHeight), "lazy blocks");
            main.scrollTop = size;
            await wait(300);
            check(blocks.every(b => !b.matches(skipped) && b.firstChild.offsetHeight > 0), "reveal blocks");
            check(main.scrollHeight === size, "table size");
            main.scrollTop = 0;
            main.insertAdjacentHTML("beforeend", '<div data-message-author-role="user"><p>late</p></div>');
            await wait(300);
            const late = main.lastChild;
            check(late.matches(skipped), "fallback");
            const before = main.scrollHeight;
            main.scrollTop = before;
            await wait(300);
            check(!late.matches(skipped) && main.scrollHeight === before, "margins");
        }
        result.style.background = "#008040";
        result.textContent = "OK";
    } catch (error) {
        result.textContent = String(error);
    }
})();
