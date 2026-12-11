(() => {
    const header = document.querySelector('header');
    if (!header) return;
    if (new URLSearchParams(window.location.search).get('visitor') === '1') return;

    header.querySelectorAll('.module-navigation, .nav-group, a.nav-link').forEach(element => {
        element.remove();
    });
    header.classList.add('module-app-header');

    const heading = header.querySelector('h1');
    if (heading) heading.textContent = '📅暨大管理學院課務系統';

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
        { href: '/', icon: '📅', label: '學期課程排課' },
        { href: '/rooms', icon: '🏫', label: '管院空間查詢' },
        { href: '/bookings', icon: '📦', label: '空間／物品預約借用' }
    ];

    for (const module of modules) {
        const link = document.createElement('a');
        link.className = 'module-menu-link';
        link.href = module.href;
        const icon = document.createElement('span');
        icon.className = 'module-menu-icon';
        icon.setAttribute('aria-hidden', 'true');
        icon.textContent = module.icon;
        const label = document.createElement('span');
        label.textContent = module.label;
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
    accountIcon.textContent = '👤';
    const accountLabel = document.createElement('span');
    accountLabel.textContent = '帳號審核';
    accountReviewLink.append(accountIcon, accountLabel);
    if (window.location.pathname === '/account-review') {
        accountReviewLink.setAttribute('aria-current', 'page');
    }
    panel.appendChild(accountReviewLink);

    navigation.appendChild(panel);
    header.insertBefore(navigation, header.firstChild);

    function setModuleNavigationVisible(isVisible) {
        navigation.style.display = isVisible ? '' : 'none';
        document.body.classList.toggle('module-user-authenticated', isVisible);
        if (!isVisible) closeModuleMenu();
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
        let isAdmin = false;
        try {
            const user = JSON.parse(localStorage.getItem('se_user') || 'null');
            isAdmin = user?.role === 'admin';
        } catch (error) {
            console.warn('無法讀取登入者資訊，已隱藏管理員模組連結。', error);
        }

        const display = isAdmin ? 'flex' : 'none';
        accountReviewLink.style.display = display;
        divider.style.display = display === 'flex' ? 'block' : 'none';
    }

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

    document.addEventListener('click', event => {
        if (!navigation.contains(event.target)) closeModuleMenu();
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') closeModuleMenu(true);
    });
    window.addEventListener('storage', updateAccountReviewLink);
})();
