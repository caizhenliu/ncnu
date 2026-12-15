(() => {
    const header = document.querySelector('header');
    if (!header) return;
    if (new URLSearchParams(window.location.search).get('visitor') === '1') return;

    header.querySelectorAll('.module-navigation, .nav-group, a.nav-link').forEach(element => {
        element.remove();
    });
    header.classList.add('module-app-header');

    const heading = header.querySelector('h1');
    if (heading) heading.innerHTML = '<img src="/static/467263702.png" alt="國立暨南國際大學 管理學院" class="header-brand-logo">';

    const navigation = document.createElement('div');
    navigation.className = 'module-navigation';
    navigation.id = 'moduleNavigation';

    const trigger = document.createElement('button');
    trigger.type = 'button';
    trigger.className = 'module-menu-trigger';
    trigger.id = 'moduleMenuTrigger';
    trigger.setAttribute('aria-label', '開啟模組選單');
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'moduleMenuPanel');
    trigger.innerHTML = '<span class="hamburger-icon" aria-hidden="true"><span class="hamburger-line"></span><span class="hamburger-line"></span><span class="hamburger-line"></span></span>';
    trigger.addEventListener('click', toggleModuleMenu);
    navigation.appendChild(trigger);

    const backdrop = document.createElement('div');
    backdrop.className = 'module-menu-backdrop';
    backdrop.id = 'moduleMenuBackdrop';
    backdrop.hidden = true;
    backdrop.addEventListener('click', () => closeModuleMenu());
    navigation.appendChild(backdrop);

    const panel = document.createElement('nav');
    panel.className = 'module-menu-panel';
    panel.id = 'moduleMenuPanel';
    panel.setAttribute('aria-label', '切換模組');
    panel.setAttribute('aria-hidden', 'true');
    panel.inert = true;

    const top = document.createElement('div');
    top.className = 'module-menu-top';
    const title = document.createElement('span');
    title.textContent = '切換模組';
    const closeButton = document.createElement('button');
    closeButton.type = 'button';
    closeButton.className = 'module-menu-close';
    closeButton.setAttribute('aria-label', '關閉模組選單');
    closeButton.textContent = '×';
    closeButton.addEventListener('click', () => closeModuleMenu(true));
    top.append(title, closeButton);
    panel.appendChild(top);

    const menuHeading = document.createElement('p');
    menuHeading.className = 'module-menu-heading';
    menuHeading.textContent = '模組清單';
    panel.appendChild(menuHeading);

    const modules = [
        { href: '/', icon: 'calendar', label: '學期課程排課' },
        { href: '/rooms', icon: 'building', label: '管院空間查詢' },
        { href: '/bookings', icon: 'package', label: '空間／物品預約借用' }
    ];

    let scheduleModuleLabel = null;
    for (const module of modules) {
        const link = document.createElement('a');
        link.className = 'module-menu-link';
        link.href = module.href;
        const icon = document.createElement('span');
        icon.className = 'module-menu-icon';
        icon.setAttribute('aria-hidden', 'true');
        icon.innerHTML = `<i class="ic ic-${module.icon} ic-only"></i>`;
        const label = document.createElement('span');
        label.textContent = module.label;
        if (module.href === '/') scheduleModuleLabel = label;
        link.append(icon, label);
        if (window.location.pathname === module.href) {
            link.setAttribute('aria-current', 'page');
        }
        panel.appendChild(link);
    }

    const divider = document.createElement('div');
    divider.className = 'module-menu-divider';
    divider.id = 'moduleMenuDivider';
    divider.setAttribute('role', 'separator');
    divider.style.display = 'none';
    panel.appendChild(divider);

    const accountReviewLink = document.createElement('a');
    accountReviewLink.id = 'userApprovalButton';
    accountReviewLink.className = 'module-menu-link account-review-link';
    accountReviewLink.href = '/account-review';
    accountReviewLink.style.display = 'none';
    const accountIcon = document.createElement('span');
    accountIcon.className = 'module-menu-icon';
    accountIcon.setAttribute('aria-hidden', 'true');
    accountIcon.innerHTML = '<i class="ic ic-user-check ic-only"></i>';
    const accountLabel = document.createElement('span');
    accountLabel.textContent = '帳號審核';
    accountReviewLink.append(accountIcon, accountLabel);
    if (window.location.pathname === '/account-review') {
        accountReviewLink.setAttribute('aria-current', 'page');
    }
    panel.appendChild(accountReviewLink);

    navigation.appendChild(panel);

    const notificationWrapper = document.createElement('div');
    notificationWrapper.className = 'module-admin-notifications';
    notificationWrapper.id = 'moduleAdminNotificationWrapper';
    notificationWrapper.style.display = 'none';

    const notificationBell = document.createElement('button');
    notificationBell.type = 'button';
    notificationBell.className = 'module-notification-bell';
    notificationBell.id = 'moduleAdminNotificationBell';
    notificationBell.style.setProperty('box-sizing', 'border-box');
    notificationBell.style.setProperty('width', '40px', 'important');
    notificationBell.style.setProperty('min-width', '40px', 'important');
    notificationBell.style.setProperty('max-width', '40px', 'important');
    notificationBell.style.setProperty('height', '40px', 'important');
    notificationBell.style.setProperty('min-height', '40px', 'important');
    notificationBell.style.setProperty('max-height', '40px', 'important');
    notificationBell.style.setProperty('padding', '0', 'important');
    notificationBell.style.setProperty('font-size', '1.15rem');
    notificationBell.style.setProperty('line-height', '1');
    notificationBell.setAttribute('aria-label', '申請通知（帳號與排課）');
    notificationBell.setAttribute('aria-expanded', 'false');
    notificationBell.setAttribute('aria-controls', 'moduleAdminNotificationPanel');
    notificationBell.innerHTML = '<i class="ic ic-bell ic-only" aria-hidden="true"></i><span class="module-notification-count" id="moduleAdminNotificationCount" hidden></span>';

    const notificationPanel = document.createElement('section');
    notificationPanel.className = 'module-notification-panel';
    notificationPanel.id = 'moduleAdminNotificationPanel';
    notificationPanel.setAttribute('aria-label', '申請通知清單');
    notificationPanel.hidden = true;

    const notificationHeader = document.createElement('div');
    notificationHeader.className = 'module-notification-header';
    const notificationTitle = document.createElement('strong');
    notificationTitle.textContent = '申請通知（帳號與排課）';
    const markReadButton = document.createElement('button');
    markReadButton.type = 'button';
    markReadButton.className = 'module-notification-mark-read';
    markReadButton.textContent = '全部標為已讀';
    notificationHeader.append(notificationTitle, markReadButton);

    const notificationList = document.createElement('div');
    notificationList.id = 'moduleAdminNotificationList';
    notificationList.setAttribute('aria-live', 'polite');
    notificationPanel.append(notificationHeader, notificationList);
    notificationWrapper.append(notificationBell, notificationPanel);

    header.insertBefore(navigation, header.firstChild);
    if (window.location.pathname !== '/' && !document.getElementById('adminNotificationWrapper')) {
        const userBar = header.querySelector('.user-bar');
        if (userBar) {
            userBar.insertBefore(notificationWrapper, userBar.lastElementChild);
        } else {
            header.insertBefore(notificationWrapper, null);
        }
    }

    function setModuleNavigationVisible(isVisible) {
        navigation.style.display = isVisible ? '' : 'none';
        document.body.classList.toggle('module-user-authenticated', isVisible);
        if (!isVisible) closeModuleMenu();
        else window.refreshModuleAdminNotifications?.();
    }

    let hasUser = false;
    try {
        hasUser = Boolean(JSON.parse(localStorage.getItem('se_user') || 'null'));
    } catch (error) {
        console.warn('無法讀取登入者資訊，已隱藏模組選單。', error);
    }
    window.setModuleNavigationVisible = setModuleNavigationVisible;
    setModuleNavigationVisible(hasUser);

    function updateAccountReviewLink() {
        let user = null;
        try {
            user = JSON.parse(localStorage.getItem('se_user') || 'null');
        } catch (error) {
            console.warn('無法讀取登入者資訊，已隱藏管理員模組連結。', error);
        }

        const isAdmin = user?.role === 'admin';
        const isStudent = user?.role === 'student';
        if (scheduleModuleLabel) {
            scheduleModuleLabel.textContent = isStudent ? '課表查詢' : '學期課程排課';
        }
        const display = isAdmin ? 'flex' : 'none';
        accountReviewLink.style.display = display;
        divider.style.display = display === 'flex' ? 'block' : 'none';
    }
    updateAccountReviewLink();

    function toggleModuleMenu() {
        if (panel.classList.contains('is-open')) {
            closeModuleMenu(true);
            return;
        }

        updateAccountReviewLink();
        panel.classList.add('is-open');
        panel.setAttribute('aria-hidden', 'false');
        panel.inert = false;
        document.body.classList.add('module-menu-open');
        backdrop.hidden = false;
        requestAnimationFrame(() => backdrop.classList.add('is-visible'));
        trigger.setAttribute('aria-expanded', 'true');
        trigger.setAttribute('aria-label', '關閉模組選單');
        closeButton.focus();
    }

    function closeModuleMenu(restoreFocus = false) {
        if (!panel.classList.contains('is-open')) return;
        panel.classList.remove('is-open');
        panel.setAttribute('aria-hidden', 'true');
        panel.inert = true;
        document.body.classList.remove('module-menu-open');
        backdrop.classList.remove('is-visible');
        window.setTimeout(() => {
            if (!panel.classList.contains('is-open')) backdrop.hidden = true;
        }, 180);
        trigger.setAttribute('aria-expanded', 'false');
        trigger.setAttribute('aria-label', '開啟模組選單');
        if (restoreFocus) trigger.focus();
    }

    window.toggleModuleMenu = toggleModuleMenu;
    window.closeModuleMenu = closeModuleMenu;

    let moduleNotifications = [];
    let teacherUnreadCount = 0;
    let notificationRefreshTimer = null;

    function getCurrentUser() {
        try {
            return JSON.parse(localStorage.getItem('se_user') || 'null');
        } catch (error) {
            return null;
        }
    }

    function getReadNotificationIds() {
        try {
            return new Set(JSON.parse(localStorage.getItem('se_admin_schedule_read_notifications') || '[]'));
        } catch (error) {
            return new Set();
        }
    }

    function closeAdminNotificationPanel() {
        notificationPanel.hidden = true;
        notificationBell.setAttribute('aria-expanded', 'false');
    }

    function openAdminNotification(notification) {
        closeAdminNotificationPanel();
        if (notification.type === 'account') {
            window.location.href = '/account-review';
        } else if (notification.type === 'booking' || notification.type === 'equipment') {
            window.location.href = '/bookings';
        } else if (notification.type === 'course') {
            window.location.href = '/';
        }
    }

    function renderModuleNotifications() {
        const user = getCurrentUser();
        const isTeacher = user?.role === 'teacher';
        notificationTitle.textContent = isTeacher ? '排課通知' : '申請通知（帳號與排課）';
        notificationBell.setAttribute('aria-label', notificationTitle.textContent);
        notificationPanel.setAttribute('aria-label', isTeacher ? '排課通知清單' : '申請通知清單');

        const readIds = getReadNotificationIds();
        const unreadCount = isTeacher
            ? Number(teacherUnreadCount) || 0
            : moduleNotifications.filter(item => !readIds.has(`${item.type}:${item.id}`)).length;

        const count = document.getElementById('moduleAdminNotificationCount');
        count.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
        count.hidden = unreadCount === 0;
        markReadButton.hidden = unreadCount === 0;

        notificationList.replaceChildren();
        if (moduleNotifications.length === 0) {
            const empty = document.createElement('p');
            empty.className = 'module-notification-empty';
            empty.textContent = isTeacher ? '目前沒有排課通知。' : '目前沒有待審核的帳號或排課申請。';
            notificationList.appendChild(empty);
            return;
        }

        if (isTeacher) {
            moduleNotifications.forEach(notification => {
                const item = document.createElement('article');
                item.className = `module-notification-item${notification.read_at ? '' : ' unread'}`;
                const title = document.createElement('strong');
                title.textContent = '排課已確認';
                const message = document.createElement('p');
                message.textContent = `「${notification.course_name}」已由管理員確認並完成指派。`;
                const time = document.createElement('time');
                const createdAt = new Date(notification.created_at);
                if (!Number.isNaN(createdAt.getTime())) {
                    time.dateTime = createdAt.toISOString();
                    time.textContent = createdAt.toLocaleString('zh-TW');
                }
                item.append(title, message, time);
                notificationList.appendChild(item);
            });
            return;
        }

        moduleNotifications.forEach(notification => {
            const key = `${notification.type}:${notification.id}`;
            const item = document.createElement('article');
            item.className = `module-notification-item${readIds.has(key) ? '' : ' unread'}`;
            const title = document.createElement('strong');
            title.textContent = notification.title;
            const message = document.createElement('p');
            message.textContent = notification.message;
            const action = document.createElement('button');
            action.type = 'button';
            action.className = 'module-notification-action';
            action.textContent = '前往審核';
            action.addEventListener('click', () => openAdminNotification(notification));
            const time = document.createElement('time');
            const createdAt = new Date(notification.created_at);
            if (!Number.isNaN(createdAt.getTime())) {
                time.dateTime = createdAt.toISOString();
                time.textContent = createdAt.toLocaleString('zh-TW');
            }
            item.append(title, message, time, action);
            notificationList.appendChild(item);
        });
    }

    async function refreshAdminNotifications() {
        // 排課頁（/）有自己的通知鈴鐺，這裡的鈴鐺沒有放進頁面，就不用重複抓資料（否則會找不到元素而報錯）
        if (!notificationWrapper.isConnected) return;
        const user = getCurrentUser();
        const role = user?.role;
        if (role !== 'admin' && role !== 'teacher') {
            notificationWrapper.style.display = 'none';
            return;
        }
        notificationWrapper.style.display = 'block';
        const token = localStorage.getItem('se_token');
        if (!token) return;

        const endpoint = role === 'teacher'
            ? '/api/schedules/notifications'
            : '/api/schedules/admin/application-notifications';

        try {
            const response = await fetch(endpoint, {
                headers: { Authorization: `Bearer ${token}` },
                cache: 'no-store'
            });
            if (!response.ok) return;
            const result = await response.json();
            moduleNotifications = result.notifications || [];
            teacherUnreadCount = result.unread_count || 0;
            renderModuleNotifications();
            if (role === 'admin') {
                window.ReviewToast?.notify(moduleNotifications);   // 有新的待審核就跳出通知
            }
        } catch (error) {
            console.error('讀取通知失敗：', error);
        }
    }

    notificationBell.addEventListener('click', () => {
        const isOpening = notificationPanel.hidden;
        notificationPanel.hidden = !isOpening;
        notificationBell.setAttribute('aria-expanded', String(isOpening));
        if (isOpening) refreshAdminNotifications();
    });

    document.addEventListener('click', event => {
        if (!notificationPanel.hidden && !notificationWrapper.contains(event.target)) {
            closeAdminNotificationPanel();
        }
    });

    markReadButton.addEventListener('click', async () => {
        const user = getCurrentUser();
        if (user?.role === 'teacher') {
            const token = localStorage.getItem('se_token');
            if (!token) return;
            try {
                const response = await fetch('/api/schedules/notifications/read', {
                    method: 'POST',
                    headers: { Authorization: `Bearer ${token}` }
                });
                if (response.ok) await refreshAdminNotifications();
            } catch (error) {
                console.error('更新排課通知狀態失敗：', error);
            }
            return;
        }
        localStorage.setItem(
            'se_admin_schedule_read_notifications',
            JSON.stringify(moduleNotifications.map(item => `${item.type}:${item.id}`))
        );
        renderModuleNotifications();
    });

    window.refreshModuleAdminNotifications = refreshAdminNotifications;
    window.addEventListener('storage', event => {
        if (event.key === 'se_user' || event.key === 'se_token') {
            refreshAdminNotifications();
        }
    });
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) refreshAdminNotifications();
    });
    refreshAdminNotifications();
    if (notificationRefreshTimer === null) {
        notificationRefreshTimer = window.setInterval(refreshAdminNotifications, 10000);
    }

    document.addEventListener('click', event => {
        if (!navigation.contains(event.target)) closeModuleMenu();
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') closeModuleMenu(true);
    });
    window.addEventListener('storage', updateAccountReviewLink);
})();
