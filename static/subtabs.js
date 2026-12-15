/* =========================================================
   子選項（分頁標籤）：把一個欄位裡很長的多張卡片分成幾個分頁，一次只顯示一頁。
   用法：
     const tabs = SubTabs.create(容器元素, [
         { id: 'form', icon: 'plus-circle', label: '登記排課', panels: ['#某張卡片', 元素, ...] },
         { id: 'list', icon: 'clipboard', label: '排課清單', panels: [...] }
     ], { key: '記住上次分頁用的名稱' });
     tabs.activate('form');
   - icon 是 /static/icons.css 裡的圖示名稱（ic-後面那段），可省略。
   - 某個分頁的卡片全部被頁面自己藏起來（例如只有管理員看得到）時，這個分頁按鈕也會自動隱藏。
   - 只剩一個分頁可用時，整排標籤會隱藏，卡片照常顯示。
   - 切換分頁會觸發 window resize，讓 FullCalendar 等元件重新計算大小。
   ========================================================= */
(function () {
    function toElements(list) {
        return (list || []).flatMap(item =>
            typeof item === 'string' ? Array.from(document.querySelectorAll(item)) : (item ? [item] : []));
    }

    // 頁面自己的顯示邏輯有沒有把這個元素藏起來（不算子選項加的 subtab-off）
    function hiddenByPage(el) {
        return el.hidden || el.style.display === 'none' || el.classList.contains('hidden');
    }

    function create(host, tabDefs, options = {}) {
        if (!host) return null;
        const storageKey = options.key ? 'subtab:' + options.key : null;
        const tabs = tabDefs.map(def => ({ ...def, panels: toElements(def.panels) }))
            .filter(tab => tab.panels.length);
        if (tabs.length < 2) return null;

        const uid = 'subtabs-' + Math.random().toString(36).slice(2, 8);
        const bar = document.createElement('div');
        bar.className = 'subtabs';
        bar.setAttribute('role', 'tablist');
        if (options.label) bar.setAttribute('aria-label', options.label);
        const indicator = document.createElement('span');
        indicator.className = 'subtabs-indicator';
        indicator.setAttribute('aria-hidden', 'true');
        bar.appendChild(indicator);

        tabs.forEach((tab, index) => {
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'subtab';
            button.id = `${uid}-tab-${index}`;
            button.setAttribute('role', 'tab');
            if (tab.icon) {
                const icon = document.createElement('i');
                icon.className = `ic ic-${tab.icon}`;
                icon.setAttribute('aria-hidden', 'true');
                button.appendChild(icon);
            }
            button.appendChild(document.createTextNode(tab.label));
            button.addEventListener('click', () => activate(tab.id, true));
            tab.button = button;
            tab.panels.forEach(panel => {
                panel.setAttribute('role', 'tabpanel');
                panel.setAttribute('aria-labelledby', button.id);
            });
            bar.appendChild(button);
        });

        // 左右方向鍵切換分頁
        bar.addEventListener('keydown', event => {
            if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
            const visible = tabs.filter(tab => !tab.button.hidden);
            let index = visible.findIndex(tab => tab.id === activeId);
            if (event.key === 'ArrowLeft') index = (index - 1 + visible.length) % visible.length;
            if (event.key === 'ArrowRight') index = (index + 1) % visible.length;
            if (event.key === 'Home') index = 0;
            if (event.key === 'End') index = visible.length - 1;
            event.preventDefault();
            activate(visible[index].id, true);
            visible[index].button.focus();
        });

        host.insertBefore(bar, host.firstChild);

        let activeId = null;
        try { activeId = storageKey && sessionStorage.getItem(storageKey); } catch (e) { /* 無痕模式等 */ }
        if (!tabs.some(tab => tab.id === activeId)) activeId = tabs[0].id;

        function available(tab) {
            return tab.panels.some(panel => !hiddenByPage(panel));
        }

        function moveIndicator() {
            const tab = tabs.find(t => t.id === activeId);
            if (!tab || tab.button.hidden) return;
            const width = tab.button.offsetWidth;
            if (!width) return;
            indicator.style.width = width + 'px';
            indicator.style.transform = `translateX(${tab.button.offsetLeft}px)`;
        }

        function render(animate) {
            const usable = tabs.filter(available);
            if (!usable.some(tab => tab.id === activeId) && usable.length) activeId = usable[0].id;
            const showBar = usable.length >= 2;
            if (bar.hidden === showBar) bar.hidden = !showBar;

            tabs.forEach(tab => {
                const isUsable = usable.includes(tab);
                if (tab.button.hidden === isUsable) tab.button.hidden = !isUsable;
                const selected = tab.id === activeId;
                if (tab.button.getAttribute('aria-selected') !== String(selected)) {
                    tab.button.setAttribute('aria-selected', String(selected));
                    tab.button.tabIndex = selected ? 0 : -1;
                }
                const off = showBar && !selected;
                tab.panels.forEach(panel => {
                    if (panel.classList.contains('subtab-off') !== off) panel.classList.toggle('subtab-off', off);
                    if (animate && selected && !hiddenByPage(panel)) {
                        panel.classList.remove('subtab-enter');
                        void panel.offsetWidth;   // 重新觸發動畫
                        panel.classList.add('subtab-enter');
                    }
                });
            });
            requestAnimationFrame(moveIndicator);
        }

        function activate(id, userAction) {
            if (!tabs.some(tab => tab.id === id)) return;
            const changed = id !== activeId;
            activeId = id;
            try { if (storageKey) sessionStorage.setItem(storageKey, id); } catch (e) { /* 忽略 */ }
            render(changed || userAction);
            if (changed) {
                // 讓日曆等元件依新的可見大小重新排版
                requestAnimationFrame(() => window.dispatchEvent(new Event('resize')));
                if (typeof options.onChange === 'function') options.onChange(id);
            }
        }

        // 動畫結束後拿掉 class，避免之後重複觸發
        tabs.forEach(tab => tab.panels.forEach(panel =>
            panel.addEventListener('animationend', event => {
                if (event.target === panel) panel.classList.remove('subtab-enter');
            })));

        // 頁面自己顯示／隱藏卡片時（登入身分不同、查詢結果出現等），重新判斷哪些分頁可用
        const observer = new MutationObserver(() => render(false));
        tabs.forEach(tab => tab.panels.forEach(panel =>
            observer.observe(panel, { attributes: true, attributeFilter: ['style', 'class', 'hidden'] })));
        window.addEventListener('resize', () => requestAnimationFrame(moveIndicator));
        // 頁面一開始還沒登入時整個區塊是隱藏的，等標籤列真的出現（有寬度）再把底色滑塊放好
        if (window.ResizeObserver) new ResizeObserver(() => moveIndicator()).observe(bar);

        render(false);
        return {
            activate: id => activate(id, false),
            get active() { return activeId; },
            bar
        };
    }

    window.SubTabs = { create };
})();
