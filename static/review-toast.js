/* =========================================================
   管理員「待審核」跳出通知（右下角提示卡）
   - 排課頁的鈴鐺與其他頁共用選單的鈴鐺，抓到通知清單後都呼叫 ReviewToast.notify(清單)。
   - 這個分頁第一次拿到清單時：有待審核就跳一張「目前有 N 筆待審核」的總覽。
   - 之後每次更新（約 10 秒一次）：出現新的申請就各跳一張；一次超過 3 筆就合併成一張。
   - 帳號註冊申請會用醒目的樣式，而且不會自動消失，要按「前往審核」或關閉。
   ========================================================= */
(function () {
    const SEEN_KEY = 'se_admin_toast_seen';
    const TYPE_INFO = {
        account:   { label: '帳號註冊申請', href: '/account-review', icon: 'user-check' },
        course:    { label: '排課申請',     href: '/',               icon: 'calendar-days' },
        booking:   { label: '教室／物品借用申請', href: '/bookings', icon: 'package' },
        equipment: { label: '課程物品申請', href: '/bookings',       icon: 'backpack' }
    };

    let stack = null;
    function getStack() {
        if (stack && stack.isConnected) return stack;
        stack = document.createElement('div');
        stack.className = 'review-toast-stack';
        stack.setAttribute('role', 'status');
        stack.setAttribute('aria-live', 'polite');
        document.body.appendChild(stack);
        return stack;
    }

    // 依登入者分開記錄，換帳號登入會重新跳總覽
    function seenKey() {
        try { return SEEN_KEY + ':' + (JSON.parse(localStorage.getItem('se_user') || 'null')?.user_id ?? ''); }
        catch (e) { return SEEN_KEY; }
    }

    function loadSeen() {
        try {
            const raw = sessionStorage.getItem(seenKey());
            return raw ? new Set(JSON.parse(raw)) : null;
        } catch (e) { return null; }
    }
    function saveSeen(set) {
        try { sessionStorage.setItem(seenKey(), JSON.stringify([...set])); } catch (e) { /* 忽略 */ }
    }

    function closeToast(toast) {
        if (!toast.isConnected || toast.classList.contains('is-leaving')) return;
        toast.classList.add('is-leaving');
        setTimeout(() => toast.remove(), 260);
    }

    function show({ title, message, href, icon, important }) {
        const toast = document.createElement('div');
        toast.className = 'review-toast' + (important ? ' is-important' : '');

        const iconEl = document.createElement('i');
        iconEl.className = `ic ic-${icon || 'bell'} ic-only review-toast-icon`;
        iconEl.setAttribute('aria-hidden', 'true');

        const body = document.createElement('div');
        body.className = 'review-toast-body';
        const titleEl = document.createElement('strong');
        titleEl.textContent = title;
        const messageEl = document.createElement('p');
        messageEl.textContent = message;
        body.append(titleEl, messageEl);

        const actions = document.createElement('div');
        actions.className = 'review-toast-actions';
        if (href) {
            const go = document.createElement('button');
            go.type = 'button';
            go.className = 'review-toast-go';
            go.textContent = '前往審核';
            go.addEventListener('click', () => {
                closeToast(toast);
                if (window.location.pathname !== href) window.location.href = href;
            });
            actions.appendChild(go);
        }
        const close = document.createElement('button');
        close.type = 'button';
        close.className = 'review-toast-close';
        close.setAttribute('aria-label', '關閉通知');
        close.innerHTML = '<i class="ic ic-x ic-only" aria-hidden="true"></i>';
        close.addEventListener('click', () => closeToast(toast));
        actions.appendChild(close);

        toast.append(iconEl, body, actions);
        const container = getStack();
        container.appendChild(toast);
        // 最多同時顯示 4 張，舊的先收掉
        const all = container.querySelectorAll('.review-toast:not(.is-leaving)');
        if (all.length > 4) closeToast(all[0]);

        // 帳號申請不自動消失；其他 10 秒後收起（滑鼠停在上面時暫停）
        if (!important) {
            let timer = setTimeout(() => closeToast(toast), 10000);
            toast.addEventListener('mouseenter', () => clearTimeout(timer));
            toast.addEventListener('mouseleave', () => { timer = setTimeout(() => closeToast(toast), 4000); });
        }
    }

    function summarize(items) {
        const counts = {};
        items.forEach(item => { counts[item.type] = (counts[item.type] || 0) + 1; });
        return Object.entries(counts)
            .map(([type, n]) => `${(TYPE_INFO[type] || { label: type }).label} ${n} 筆`)
            .join('、');
    }

    function notify(notifications) {
        const list = Array.isArray(notifications) ? notifications : [];
        const keys = list.map(item => `${item.type}:${item.id}`);
        const seen = loadSeen();

        // 這個分頁第一次：跳一張總覽，之後只跳新的
        if (seen === null) {
            saveSeen(new Set(keys));
            if (list.length) {
                const hasAccount = list.some(item => item.type === 'account');
                show({
                    title: `目前有 ${list.length} 筆待審核`,
                    message: summarize(list),
                    href: hasAccount ? '/account-review' : (TYPE_INFO[list[0].type] || {}).href,
                    icon: 'bell',
                    important: hasAccount
                });
            }
            return;
        }

        const fresh = list.filter(item => !seen.has(`${item.type}:${item.id}`));
        // 已處理掉的申請從記錄移除，只保留現在還在的
        saveSeen(new Set(keys));
        if (!fresh.length) return;

        if (fresh.length > 3) {
            const hasAccount = fresh.some(item => item.type === 'account');
            show({
                title: `有 ${fresh.length} 筆新的待審核`,
                message: summarize(fresh),
                href: hasAccount ? '/account-review' : (TYPE_INFO[fresh[0].type] || {}).href,
                icon: 'bell',
                important: hasAccount
            });
            return;
        }
        fresh.forEach(item => {
            const info = TYPE_INFO[item.type] || { label: item.title, href: null, icon: 'bell' };
            show({
                title: `新的${item.title || info.label}`,
                message: item.message || '',
                href: info.href,
                icon: info.icon,
                important: item.type === 'account'
            });
        });
    }

    // 登出或換帳號時清掉記錄，下次登入重新跳總覽
    window.addEventListener('storage', event => {
        if (event.key === 'se_user' && !event.newValue) {
            try { sessionStorage.removeItem(SEEN_KEY); } catch (e) { /* 忽略 */ }
        }
    });

    window.ReviewToast = { notify, show };
})();
