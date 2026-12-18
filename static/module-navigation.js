(() => {
    const EYE_OPEN_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>';
    const EYE_CLOSED_SVG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c6.5 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.53 13.53 0 0 0 2 12s3.5 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" x2="22" y1="2" y2="22"/></svg>';

    function initPasswordToggles() {
        document.querySelectorAll('input[type="password"]').forEach(input => {
            if (input.closest('.password-input-wrap')) return;
            const wrap = document.createElement('div');
            wrap.className = 'password-input-wrap';
            input.parentNode.insertBefore(wrap, input);
            wrap.appendChild(input);

            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'password-toggle-btn';
            btn.setAttribute('aria-label', '顯示密碼');
            btn.setAttribute('aria-pressed', 'false');
            btn.innerHTML = EYE_OPEN_SVG;

            const syncButton = visible => {
                input.type = visible ? 'text' : 'password';
                btn.setAttribute('aria-label', visible ? '隱藏密碼' : '顯示密碼');
                btn.setAttribute('aria-pressed', visible ? 'true' : 'false');
                btn.innerHTML = visible ? EYE_CLOSED_SVG : EYE_OPEN_SVG;
            };

            btn.addEventListener('click', () => {
                syncButton(input.type === 'password');
                input.focus();
            });
            input.form?.addEventListener('reset', () => {
                syncButton(false);
            });
            wrap.appendChild(btn);
        });
    }
    initPasswordToggles();

    const header = document.querySelector('header');
    if (!header) return;

    header.querySelectorAll('.module-navigation, .nav-group, a.nav-link').forEach(element => {
        element.remove();
    });
    header.classList.add('module-app-header');

    const heading = header.querySelector('h1');
    if (heading) {
        heading.innerHTML = '<a href="/" class="header-brand-link" aria-label="回到首頁"><img src="/static/467263702.png" alt="國立暨南國際大學 管理學院" class="header-brand-logo"></a>';
        const brandLink = heading.querySelector('.header-brand-link');
        if (brandLink) {
            brandLink.addEventListener('click', event => {
                const role = getCurrentUser()?.role;
                if (
                    window.location.pathname === '/' &&
                    (role === 'student' || role === 'teacher' || role === 'admin') &&
                    typeof window.openRoleHomeView === 'function'
                ) {
                    event.preventDefault();
                    closeModuleMenu();
                    window.openRoleHomeView();
                }
            });
        }
    }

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
    const title = document.createElement('img');
    title.src = '/static/ncnu-menu-logo.png';
    title.alt = '國立暨南國際大學 管理學院';
    title.className = 'module-menu-logo';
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
    menuHeading.textContent = '選單列表';
    panel.appendChild(menuHeading);

    const homeLink = document.createElement('a');
    homeLink.className = 'module-menu-link';
    homeLink.id = 'moduleHomeLink';
    homeLink.href = '/';
    homeLink.style.display = 'none';
    const homeIcon = document.createElement('span');
    homeIcon.className = 'module-menu-icon';
    homeIcon.setAttribute('aria-hidden', 'true');
    homeIcon.innerHTML = '<i class="ic ic-home ic-only"></i>';
    const homeLabel = document.createElement('span');
    homeLabel.textContent = '首頁';
    homeLink.append(homeIcon, homeLabel);
    homeLink.addEventListener('click', event => {
        const role = getCurrentUser()?.role;
        if (
            window.location.pathname === '/' &&
            (role === 'student' || role === 'teacher' || role === 'admin') &&
            typeof window.openRoleHomeView === 'function'
        ) {
            event.preventDefault();
            closeModuleMenu();
            window.openRoleHomeView();
        }
    });
    panel.appendChild(homeLink);

    const studentPlannerLink = document.createElement('a');
    studentPlannerLink.id = 'moduleStudentPlannerLink';
    studentPlannerLink.className = 'module-menu-link';
    studentPlannerLink.href = '/?view=planner';
    studentPlannerLink.style.display = 'none';
    const spIcon = document.createElement('span');
    spIcon.className = 'module-menu-icon';
    spIcon.setAttribute('aria-hidden', 'true');
    spIcon.innerHTML = '<i class="ic ic-calendar-days ic-only"></i>';
    const spLabel = document.createElement('span');
    spLabel.textContent = '排課表';
    studentPlannerLink.append(spIcon, spLabel);
    studentPlannerLink.addEventListener('click', event => {
        const role = getCurrentUser()?.role;
        if (
            window.location.pathname === '/' &&
            role === 'student' &&
            typeof window.openStudentPlannerView === 'function'
        ) {
            event.preventDefault();
            closeModuleMenu();
            window.openStudentPlannerView();
        }
    });
    panel.appendChild(studentPlannerLink);

    const modules = [
        { href: '/', icon: 'calendar', label: '學期課程排課', requiresLogin: true },
        { href: '/rooms', icon: 'building', label: '管院空間查詢', requiresLogin: false },
        { href: '/bookings', icon: 'package', label: '空間／物品預約借用', requiresLogin: true }
    ];

    let scheduleModuleLink = null;
    let scheduleModuleLabel = null;
    let scheduleModuleIcon = null;
    const guestRestrictedLinks = [];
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
        if (module.href === '/') {
            scheduleModuleLink = link;
            scheduleModuleLabel = label;
            scheduleModuleIcon = icon;
            link.addEventListener('click', event => {
                const role = getCurrentUser()?.role;
                if (
                    window.location.pathname === '/' &&
                    (role === 'student' || role === 'teacher' || role === 'admin') &&
                    typeof window.openRoleScheduleView === 'function'
                ) {
                    event.preventDefault();
                    closeModuleMenu();
                    window.openRoleScheduleView();
                }
            });
        }
        link.append(icon, label);
        if (module.requiresLogin) {
            const badge = document.createElement('span');
            badge.className = 'module-menu-login-badge';
            badge.textContent = '需登入';
            badge.hidden = true;
            link.appendChild(badge);
            guestRestrictedLinks.push({ link, badge });
            link.addEventListener('click', event => {
                if (!getCurrentUser()) {
                    event.preventDefault();
                    closeModuleMenu();
                    window.location.href = '/?login=1';
                }
            });
        }
        if (window.location.pathname === module.href || (module.href === '/rooms' && Boolean(document.getElementById('roomList')))) {
            link.setAttribute('aria-current', 'page');
        }
        panel.appendChild(link);
    }

    const scheduleQueryLink = document.createElement('a');
    scheduleQueryLink.id = 'moduleScheduleQueryLink';
    scheduleQueryLink.className = 'module-menu-link';
    scheduleQueryLink.href = '/?view=query';
    scheduleQueryLink.style.display = 'none';
    const sqIcon = document.createElement('span');
    sqIcon.className = 'module-menu-icon';
    sqIcon.setAttribute('aria-hidden', 'true');
    sqIcon.innerHTML = '<i class="ic ic-search ic-only"></i>';
    const sqLabel = document.createElement('span');
    sqLabel.textContent = '課表查詢';
    scheduleQueryLink.append(sqIcon, sqLabel);
    scheduleQueryLink.addEventListener('click', event => {
        const role = getCurrentUser()?.role;
        if (
            window.location.pathname === '/' &&
            role === 'teacher' &&
            typeof window.openTeacherQueryView === 'function'
        ) {
            event.preventDefault();
            closeModuleMenu();
            window.openTeacherQueryView();
        }
    });
    if (scheduleModuleLink?.nextSibling) {
        panel.insertBefore(scheduleQueryLink, scheduleModuleLink.nextSibling);
    } else {
        panel.appendChild(scheduleQueryLink);
    }

    const announcementLink = document.createElement('a');
    announcementLink.id = 'moduleAnnouncementsLink';
    announcementLink.className = 'module-menu-link';
    announcementLink.href = '/announcements';
    const annIcon = document.createElement('span');
    annIcon.className = 'module-menu-icon';
    annIcon.setAttribute('aria-hidden', 'true');
    annIcon.innerHTML = '<i class="ic ic-message ic-only"></i>';
    const annLabel = document.createElement('span');
    annLabel.textContent = '公告欄';
    const annLoginBadge = document.createElement('span');
    annLoginBadge.className = 'module-menu-login-badge';
    annLoginBadge.textContent = '需登入';
    annLoginBadge.hidden = true;
    announcementLink.append(annIcon, annLabel, annLoginBadge);
    guestRestrictedLinks.push({ link: announcementLink, badge: annLoginBadge });
    announcementLink.addEventListener('click', event => {
        if (!getCurrentUser()) {
            event.preventDefault();
            closeModuleMenu();
            window.location.href = '/?login=1';
        }
    });
    if (window.location.pathname === '/announcements') {
        announcementLink.setAttribute('aria-current', 'page');
    }
    panel.appendChild(announcementLink);

    const lostFoundLink = document.createElement('a');
    lostFoundLink.id = 'moduleLostFoundLink';
    lostFoundLink.className = 'module-menu-link';
    lostFoundLink.href = '/lost-found';
    lostFoundLink.style.display = 'none';
    const lfIcon = document.createElement('span');
    lfIcon.className = 'module-menu-icon';
    lfIcon.setAttribute('aria-hidden', 'true');
    lfIcon.innerHTML = '<i class="ic ic-backpack ic-only"></i>';
    const lfLabel = document.createElement('span');
    lfLabel.textContent = '失物招領';
    const lfLoginBadge = document.createElement('span');
    lfLoginBadge.className = 'module-menu-login-badge';
    lfLoginBadge.textContent = '需登入';
    lfLoginBadge.hidden = true;
    lostFoundLink.append(lfIcon, lfLabel, lfLoginBadge);
    guestRestrictedLinks.push({ link: lostFoundLink, badge: lfLoginBadge });
    lostFoundLink.addEventListener('click', event => {
        if (!getCurrentUser()) {
            event.preventDefault();
            closeModuleMenu();
            window.location.href = '/?login=1';
        }
    });
    if (window.location.pathname === '/lost-found') {
        lostFoundLink.setAttribute('aria-current', 'page');
    }
    panel.appendChild(lostFoundLink);

    const accountManageLink = document.createElement('a');
    accountManageLink.id = 'moduleAccountManageLink';
    accountManageLink.className = 'module-menu-link';
    accountManageLink.href = '/account';
    accountManageLink.style.display = 'none';
    const accountManageIcon = document.createElement('span');
    accountManageIcon.className = 'module-menu-icon';
    accountManageIcon.setAttribute('aria-hidden', 'true');
    accountManageIcon.innerHTML = '<i class="ic ic-user ic-only"></i>';
    const accountManageLabel = document.createElement('span');
    accountManageLabel.textContent = '帳號管理';
    accountManageLink.append(accountManageIcon, accountManageLabel);
    if (window.location.pathname === '/account') {
        accountManageLink.setAttribute('aria-current', 'page');
    }
    panel.appendChild(accountManageLink);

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
    notificationBell.style.setProperty('width', '36px', 'important');
    notificationBell.style.setProperty('min-width', '36px', 'important');
    notificationBell.style.setProperty('max-width', '36px', 'important');
    notificationBell.style.setProperty('height', '36px', 'important');
    notificationBell.style.setProperty('min-height', '36px', 'important');
    notificationBell.style.setProperty('max-height', '36px', 'important');
    notificationBell.style.setProperty('padding', '0', 'important');
    notificationBell.style.setProperty('font-size', '1.05rem');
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
    setModuleNavigationVisible(hasUser || window.location.pathname === '/rooms' || Boolean(document.getElementById('roomList')));

    function updateAccountReviewLink() {
        let user = null;
        try {
            user = JSON.parse(localStorage.getItem('se_user') || 'null');
        } catch (error) {
            console.warn('無法讀取登入者資訊，已隱藏管理員模組連結。', error);
        }

        const isAdmin = user?.role === 'admin';
        const isStudent = user?.role === 'student';
        const isTeacher = user?.role === 'teacher';
        const hasHome = isStudent || isTeacher || isAdmin;
        homeLink.style.display = hasHome ? 'flex' : 'none';
        if (scheduleModuleLink) {
            scheduleModuleLink.href = hasHome ? '/?view=schedule' : '/';
        }
        if (scheduleModuleLabel) {
            scheduleModuleLabel.textContent = isStudent ? '課表查詢' : '學期課程排課';
        }
        if (scheduleModuleIcon) {
            scheduleModuleIcon.innerHTML = isStudent
                ? '<i class="ic ic-search ic-only"></i>'
                : '<i class="ic ic-calendar ic-only"></i>';
        }
        scheduleQueryLink.style.display = isTeacher ? 'flex' : 'none';
        studentPlannerLink.style.display = isStudent ? 'flex' : 'none';
        if (window.location.pathname === '/') {
            if (hasHome) {
                const homeActive = typeof window.isRoleHomeActive === 'function'
                    ? window.isRoleHomeActive()
                    : !['schedule', 'query', 'planner'].includes(new URLSearchParams(window.location.search).get('view') || '');
                const teacherQueryActive = isTeacher && (
                    typeof window.isTeacherQueryActive === 'function'
                        ? window.isTeacherQueryActive()
                        : new URLSearchParams(window.location.search).get('view') === 'query'
                );
                const studentPlannerActive = isStudent && (
                    typeof window.isStudentPlannerActive === 'function'
                        ? window.isStudentPlannerActive()
                        : new URLSearchParams(window.location.search).get('view') === 'planner'
                );
                if (homeActive) {
                    homeLink.setAttribute('aria-current', 'page');
                    scheduleModuleLink?.removeAttribute('aria-current');
                    scheduleQueryLink.removeAttribute('aria-current');
                    studentPlannerLink.removeAttribute('aria-current');
                } else if (studentPlannerActive) {
                    homeLink.removeAttribute('aria-current');
                    scheduleModuleLink?.removeAttribute('aria-current');
                    scheduleQueryLink.removeAttribute('aria-current');
                    studentPlannerLink.setAttribute('aria-current', 'page');
                } else if (teacherQueryActive) {
                    homeLink.removeAttribute('aria-current');
                    scheduleModuleLink?.removeAttribute('aria-current');
                    scheduleQueryLink.setAttribute('aria-current', 'page');
                    studentPlannerLink.removeAttribute('aria-current');
                } else {
                    homeLink.removeAttribute('aria-current');
                    scheduleModuleLink?.setAttribute('aria-current', 'page');
                    scheduleQueryLink.removeAttribute('aria-current');
                    studentPlannerLink.removeAttribute('aria-current');
                }
            } else if (!document.getElementById('roomList')) {
                homeLink.removeAttribute('aria-current');
                scheduleModuleLink?.setAttribute('aria-current', 'page');
                scheduleQueryLink.removeAttribute('aria-current');
                studentPlannerLink.removeAttribute('aria-current');
            }
        }
        const display = isAdmin ? 'flex' : 'none';
        accountReviewLink.style.display = display;
        divider.style.display = display === 'flex' ? 'block' : 'none';
        annLabel.textContent = isAdmin ? '公告管理' : '公告欄';
        announcementLink.style.display = 'flex';
        lostFoundLink.style.display = 'flex';
        accountManageLink.style.display = (isStudent || isTeacher) ? 'flex' : 'none';
        const isGuest = !user;
        for (const item of guestRestrictedLinks) {
            item.badge.hidden = !isGuest;
            item.link.classList.toggle('is-login-required', isGuest);
        }
    }
    window.updateModuleNavigationState = updateAccountReviewLink;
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
        const user = getCurrentUser();
        const storageKey = user?.role === 'student'
            ? `se_student_booking_read_notifications_${user.user_id}`
            : 'se_admin_schedule_read_notifications';
        try {
            return new Set(JSON.parse(localStorage.getItem(storageKey) || '[]'));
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
        const isStudent = user?.role === 'student';
        notificationTitle.textContent = isStudent
            ? '借用通知'
            : (isTeacher ? '排課通知' : '申請通知（帳號與排課）');
        notificationBell.setAttribute('aria-label', notificationTitle.textContent);
        notificationPanel.setAttribute(
            'aria-label',
            isStudent ? '借用通知清單' : (isTeacher ? '排課通知清單' : '申請通知清單')
        );

        const readIds = getReadNotificationIds();
        const unreadCount = isTeacher
            ? Number(teacherUnreadCount) || 0
            : isStudent
            ? moduleNotifications.filter(item => !readIds.has(`booking_review:${item.id}`)).length
            : moduleNotifications.filter(item => !readIds.has(`${item.type}:${item.id}`)).length;

        const count = document.getElementById('moduleAdminNotificationCount');
        count.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
        count.hidden = unreadCount === 0;
        markReadButton.hidden = unreadCount === 0;

        notificationList.replaceChildren();
        if (moduleNotifications.length === 0) {
            const empty = document.createElement('p');
            empty.className = 'module-notification-empty';
            empty.textContent = isStudent
                ? '目前沒有借用審核通知。'
                : (isTeacher ? '目前沒有排課通知。' : '目前沒有待審核的帳號或排課申請。');
            notificationList.appendChild(empty);
            return;
        }

        if (isStudent) {
            moduleNotifications.forEach(notification => {
                const key = `booking_review:${notification.id}`;
                const item = document.createElement('article');
                item.className = `module-notification-item${readIds.has(key) ? '' : ' unread'}`;
                const title = document.createElement('strong');
                title.textContent = notification.title;
                const message = document.createElement('p');
                message.textContent = notification.message;
                const action = document.createElement('button');
                action.type = 'button';
                action.className = 'module-notification-action';
                action.textContent = '查看紀錄';
                action.addEventListener('click', () => {
                    closeAdminNotificationPanel();
                    window.location.href = '/bookings';
                });
                const time = document.createElement('time');
                const createdAt = new Date(notification.created_at);
                if (!Number.isNaN(createdAt.getTime())) {
                    time.dateTime = createdAt.toISOString();
                    time.textContent = createdAt.toLocaleString('zh-TW', { timeZone: 'Asia/Taipei' });
                }
                item.append(title, message, time, action);
                notificationList.appendChild(item);
            });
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
                    time.textContent = createdAt.toLocaleString('zh-TW', { timeZone: 'Asia/Taipei' });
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
                time.textContent = createdAt.toLocaleString('zh-TW', { timeZone: 'Asia/Taipei' });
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
        if (role !== 'admin' && role !== 'teacher' && role !== 'student') {
            notificationWrapper.style.display = 'none';
            return;
        }
        notificationWrapper.style.display = 'block';
        const token = localStorage.getItem('se_token');
        if (!token) return;

        const endpoint = role === 'student'
            ? '/api/bookings/notifications'
            : (role === 'teacher'
                ? '/api/schedules/notifications'
                : '/api/schedules/admin/application-notifications');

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
        if (user?.role === 'student') {
            localStorage.setItem(
                `se_student_booking_read_notifications_${user.user_id}`,
                JSON.stringify(moduleNotifications.map(item => `booking_review:${item.id}`))
            );
            renderModuleNotifications();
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
