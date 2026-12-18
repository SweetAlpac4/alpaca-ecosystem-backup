(() => {
    "use strict";
    if (location.origin !== "https://chatgpt.com" || window !== window.top ||
        !window.IntersectionObserver || !CSS.supports("content-visibility", "hidden")) return;

    const turn = '[data-testid^="conversation-turn-"], [data-turn-id], article[data-turn], section[data-turn]';
    const message = '[data-message-author-role="user"], [data-message-author-role="assistant"]';
    const candidate = turn + ", " + message;
    const heavy = 'pre, table, .katex-display, math[display="block"], mjx-container[display="true"]';
    const tracked = "data-lb-turn";
    const watched = "[data-lb-turn], " + heavy;
    const skipped = "data-lb-skipped";
    const height = "--lb-box-height";
    const turns = new Map(); // Turn -> lazy blocks observed while the turn is visible.
    const pending = new Set();
    const pinned = new Set();
    let timer, resizeTimer, removed = false, paused = false;
    let notice, hideTimer, statusTimer, announced = false;

    function dismissStatus() {
        clearTimeout(statusTimer);
        clearTimeout(hideTimer);
        notice?.remove();
        notice = undefined;
    }

    function showStatus() {
        dismissStatus();
        if (!document.body) return;
        let hidden = 0;
        for (const box of turns.keys()) {
            if (box.hasAttribute(skipped)) hidden++;
        }
        if (turns.size) announced = true;
        notice = document.createElement("div");
        notice.setAttribute("data-lb-status", paused ? "paused" : "active");
        notice.setAttribute("role", "status");
        notice.textContent = paused ? "Virtualisasi dijeda · Semua pesan ditampilkan"
            : "Virtualisasi aktif · " + (turns.size
                ? hidden + " dari " + turns.size + " pesan dilewati"
                : "Belum ada pesan terdeteksi");
        document.body.appendChild(notice);
        hideTimer = setTimeout(dismissStatus, 4500);
    }

    function restore(box) {
        if (!box.hasAttribute(skipped)) return;
        box.removeAttribute(skipped);
        box.style.removeProperty(height);
    }

    function protect(box) {
        const selection = document.getSelection();
        return box.contains(document.activeElement) ||
            (selection && !selection.isCollapsed && selection.containsNode(box, true)) ||
            box.querySelector('textarea, [contenteditable="true"], video, audio, iframe');
    }

    function release(box) {
        observer.unobserve(box);
        empty?.unobserve(box);
        pinned.delete(box);
        restore(box);
    }

    function forgetBlocks(blocks) {
        for (const block of blocks) release(block);
        blocks.clear();
    }

    function forget(box, blocks) {
        forgetBlocks(blocks);
        release(box);
        box.removeAttribute(tracked);
        turns.delete(box);
    }

    function scanBlocks(root, blocks) {
        for (const block of root.querySelectorAll(heavy)) {
            if (blocks.has(block) || block.parentElement.closest(heavy)) continue;
            blocks.add(block);
            observer.observe(block);
        }
    }

    function owner(node) {
        return node.closest(turn) || node.closest(message);
    }

    function recheck(box) {
        observer.unobserve(box);
        observer.observe(box);
    }

    // An empty offscreen reply may acquire height without crossing the viewport.
    const empty = window.ResizeObserver && new ResizeObserver(entries => {
        for (const {target, contentRect} of entries) {
            if (!contentRect.height || !contentRect.width || !target.isConnected || paused) continue;
            if (!turns.has(target) && !turns.get(owner(target))?.has(target)) continue;
            empty.unobserve(target);
            recheck(target);
        }
    });

    // Use the geometry delivered with each intersection. Never alternate style
    // writes with synchronous layout reads, even on the initial long thread.
    const observer = new IntersectionObserver(entries => {
        if (paused) return;
        for (const {target: box, boundingClientRect, isIntersecting} of entries) {
            if (!box.isConnected) continue;
            const blocks = turns.get(box);
            if (!blocks && !turns.get(owner(box))?.has(box)) continue;
            pinned.delete(box);
            if (isIntersecting) {
                empty?.unobserve(box);
                restore(box);
                if (blocks) scanBlocks(box, blocks);
                continue;
            }
            if (box.hasAttribute(skipped)) continue;
            if (boundingClientRect.height <= 0 || boundingClientRect.width <= 0) {
                empty?.observe(box);
                continue;
            }
            if (protect(box)) {
                pinned.add(box);
                continue;
            }
            if (blocks) forgetBlocks(blocks);
            box.style.setProperty(height, boundingClientRect.height + "px");
            box.setAttribute(skipped, "");
        }
        if (!announced && turns.size) showStatus();
    }, {rootMargin: "120px 0px"});

    function track(node) {
        const box = owner(node);
        if (!box || turns.has(box) || !box.closest("main")) return;
        turns.set(box, new Set());
        box.setAttribute(tracked, "");
        observer.observe(box);
    }

    function sweep() {
        for (const [box, blocks] of turns) {
            if (!box.isConnected || owner(box) !== box || !box.closest("main")) {
                forget(box, blocks);
                continue;
            }
            for (const block of blocks) {
                if (box.contains(block)) continue;
                release(block);
                blocks.delete(block);
            }
        }
    }

    function flush() {
        timer = undefined;
        if (removed) sweep();
        removed = false;
        const changed = new Set();
        for (const node of pending) {
            if (!node.isConnected) continue;
            const box = owner(node);
            if (box) {
                track(box);
                if (turns.has(box) && !box.hasAttribute(skipped) &&
                    (node.matches(heavy) || node.querySelector(heavy))) changed.add(box);
            } else {
                for (const match of node.querySelectorAll(candidate)) track(match);
            }
        }
        for (const box of changed) scanBlocks(box, turns.get(box));
        retryPinned();
        pending.clear();
    }

    // Ignore text tokens. Coalesce structural changes during streaming, and
    // only sweep the registry when a turn or a heavy block could have gone.
    const mutations = new MutationObserver(records => {
        for (const record of records) {
            if (record.type === "attributes") {
                if (turns.has(record.target)) removed = true;
                if (record.target.matches(candidate)) pending.add(record.target);
                continue;
            }
            for (const node of record.addedNodes) {
                if (node.nodeType === 1) pending.add(node);
            }
            for (const node of record.removedNodes) {
                if (node.nodeType === 1 && (node.matches(watched) || node.querySelector(watched)))
                    removed = true;
            }
        }
        if ((pending.size || removed) && timer === undefined) timer = setTimeout(flush, 80);
    });

    function stop() {
        dismissStatus();
        mutations.disconnect();
        observer.disconnect();
        empty?.disconnect();
        clearTimeout(timer);
        clearTimeout(resizeTimer);
        timer = undefined;
        pending.clear();
        pinned.clear();
        removed = false;
        for (const [box, blocks] of turns) forget(box, blocks);
    }

    function start() {
        if (paused) return;
        for (const node of document.querySelectorAll(candidate)) track(node);
        mutations.observe(document, {subtree: true, childList: true,
            attributeFilter: ["data-testid", "data-turn-id", "data-turn", "data-message-author-role"]});
    }

    function retryPinned() {
        for (const box of pinned) {
            if (protect(box)) continue;
            pinned.delete(box);
            recheck(box);
        }
    }

    document.addEventListener("selectionchange", retryPinned);
    document.addEventListener("focusout", retryPinned);
    document.addEventListener("keydown", event => {
        if (event.repeat) return;
        const toggle = event.altKey && event.shiftKey &&
            (event.code === "KeyV" || event.key.toLowerCase() === "v");
        const find = (event.ctrlKey || event.metaKey) && event.code === "KeyF";
        if (!toggle && !find) return;
        paused = find || !paused;
        if (paused) {
            stop();
            showStatus();
        } else {
            dismissStatus();
            start();
            // Let the first intersection batch restore the offscreen count.
            statusTimer = setTimeout(showStatus, 200);
        }
    }, true);
    window.addEventListener("resize", () => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => { stop(); start(); }, 250);
    });
    window.addEventListener("pagehide", stop);
    window.addEventListener("pageshow", event => { if (event.persisted) start(); });
    start();
})();
