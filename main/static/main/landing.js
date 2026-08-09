(() => {
    const header = document.querySelector('[data-header]');
    const menuButton = document.querySelector('[data-menu-button]');
    const mobilePanel = document.querySelector('[data-mobile-panel]');

    const syncHeader = () => header?.classList.toggle('scrolled', window.scrollY > 24);
    syncHeader();
    window.addEventListener('scroll', syncHeader, { passive: true });

    const setMenuState = (isOpen) => {
        mobilePanel?.classList.toggle('open', isOpen);
        document.body.classList.toggle('menu-open', isOpen);
        mobilePanel?.setAttribute('aria-hidden', String(!isOpen));
        menuButton?.setAttribute('aria-expanded', String(isOpen));
        menuButton?.setAttribute('aria-label', isOpen ? 'Menyuni yopish' : 'Menyuni ochish');
        menuButton?.querySelector('use')?.setAttribute('href', isOpen ? '#i-close' : '#i-menu');
    };

    menuButton?.addEventListener('click', () => {
        setMenuState(!mobilePanel?.classList.contains('open'));
    });

    mobilePanel?.querySelectorAll('a').forEach((link) => link.addEventListener('click', () => {
        setMenuState(false);
    }));

    document.addEventListener('click', (event) => {
        if (!mobilePanel?.classList.contains('open')) return;
        if (mobilePanel.contains(event.target) || menuButton?.contains(event.target)) return;
        setMenuState(false);
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') setMenuState(false);
    });

    window.addEventListener('resize', () => {
        if (window.innerWidth > 1080) setMenuState(false);
    }, { passive: true });

    const revealItems = document.querySelectorAll('.reveal');
    const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            entry.target.classList.add('visible');
            observer.unobserve(entry.target);
        });
    }, { threshold: 0.12, rootMargin: '0px 0px -30px' });
    revealItems.forEach((item) => revealObserver.observe(item));

    const timeline = document.querySelector('[data-timeline]');
    if (timeline) {
        const timelineObserver = new IntersectionObserver(([entry]) => {
            if (entry.isIntersecting) timeline.classList.add('in-view');
        }, { threshold: 0.25 });
        timelineObserver.observe(timeline);
    }

    const rolesGrid = document.querySelector('[data-roles-grid]');
    const showRoles = document.querySelector('[data-show-roles]');
    const filterButtons = document.querySelectorAll('[data-role-filter]');
    let expanded = false;

    const updateShowButton = () => {
        if (!showRoles) return;
        showRoles.innerHTML = expanded ? 'Rollarni qisqartirish <span>↑</span>' : 'Barcha rollarni ko‘rish <span>↓</span>';
    };

    showRoles?.addEventListener('click', () => {
        expanded = !expanded;
        rolesGrid?.classList.toggle('expanded', expanded);
        updateShowButton();
    });

    filterButtons.forEach((button) => button.addEventListener('click', () => {
        const filter = button.dataset.roleFilter;
        filterButtons.forEach((item) => item.classList.toggle('active', item === button));
        rolesGrid?.querySelectorAll('[data-role]').forEach((card) => {
            card.classList.toggle('is-filtered', filter !== 'all' && card.dataset.role !== filter);
        });
        expanded = filter !== 'all';
        rolesGrid?.classList.toggle('expanded', expanded);
        if (showRoles) showRoles.hidden = filter !== 'all';
        updateShowButton();
    }));

    const commandTabs = document.querySelectorAll('[data-command-tab]');
    const commandPanels = document.querySelectorAll('[data-command-panel]');
    commandTabs.forEach((tab) => tab.addEventListener('click', () => {
        const selected = tab.dataset.commandTab;
        commandTabs.forEach((item) => item.classList.toggle('active', item === tab));
        commandPanels.forEach((panel) => panel.classList.toggle('active', panel.dataset.commandPanel === selected));
    }));

    document.querySelectorAll('.faq-list details').forEach((details) => {
        details.addEventListener('toggle', () => {
            if (!details.open) return;
            document.querySelectorAll('.faq-list details[open]').forEach((other) => {
                if (other !== details) other.open = false;
            });
        });
    });
})();
