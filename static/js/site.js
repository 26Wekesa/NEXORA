document.querySelectorAll('.service-card, .process-list div, .section-heading').forEach((element) => {
    element.classList.add('reveal');
});

if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add('visible');
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12 });
    document.querySelectorAll('.reveal').forEach((element) => observer.observe(element));
} else {
    document.querySelectorAll('.reveal').forEach((element) => element.classList.add('visible'));
}

document.querySelectorAll('[data-filter]').forEach((button) => {
    button.addEventListener('click', () => {
        const filter = button.dataset.filter;
        document.querySelectorAll('[data-filter]').forEach((item) => item.classList.remove('active'));
        button.classList.add('active');
        document.querySelectorAll('[data-category]').forEach((item) => {
            item.hidden = filter !== 'all' && item.dataset.category !== filter;
        });

        document.querySelectorAll('[data-cart-form]').forEach((form) => {
            form.addEventListener('submit', async (event) => {
                event.preventDefault();
                const button = form.querySelector('button');
                const originalText = button.textContent;
                button.disabled = true;
                button.textContent = 'Adding...';
                try {
                    const response = await fetch(form.action, {
                        method: 'POST',
                        body: new FormData(form),
                        headers: { 'X-Requested-With': 'XMLHttpRequest' },
                    });
                    const data = await response.json();
                    if (data.success) {
                        button.textContent = 'Added';
                        window.setTimeout(() => {
                            button.textContent = originalText;
                            button.disabled = false;
                        }, 1200);
                    } else {
                        throw new Error('Could not add product');
                    }
                } catch (error) {
                    button.textContent = originalText;
                    button.disabled = false;
                }
            });
        });
    });
});

const header = document.querySelector('[data-site-header]');
window.addEventListener('scroll', () => {
    if (header && window.scrollY > 300) {
        header.classList.add('is-scrolled');
    } else {
        header.classList.remove('is-scrolled');
    }
}, { passive: true });

document.querySelectorAll('.staff-menu-button').forEach((button) => {
    button.addEventListener('click', () => {
        const shell = button.closest('.staff-shell');
        if (!shell) return;
        if (window.matchMedia('(max-width: 760px)').matches) {
            shell.classList.toggle('sidebar-open');
            button.setAttribute('aria-expanded', shell.classList.contains('sidebar-open'));
        } else {
            shell.classList.toggle('sidebar-collapsed');
            button.setAttribute('aria-expanded', !shell.classList.contains('sidebar-collapsed'));
        }
    });
});

const syncStaffNavigation = () => {
    document.querySelectorAll('.staff-shell').forEach((shell) => {
        const button = shell.querySelector('.staff-menu-button');
        if (!button) return;
        if (window.matchMedia('(max-width: 760px)').matches) {
            button.setAttribute('aria-expanded', shell.classList.contains('sidebar-open'));
        } else {
            shell.classList.remove('sidebar-open');
            button.setAttribute('aria-expanded', !shell.classList.contains('sidebar-collapsed'));
        }
    });
};

syncStaffNavigation();
window.addEventListener('resize', syncStaffNavigation);

document.querySelectorAll('.staff-nav a, .staff-sidebar-footer a').forEach((link) => {
    link.addEventListener('click', () => {
        const shell = link.closest('.staff-shell');
        const button = shell && shell.querySelector('.staff-menu-button');
        if (shell && window.matchMedia('(max-width: 760px)').matches) {
            shell.classList.remove('sidebar-open');
            if (button) button.setAttribute('aria-expanded', 'false');
        }
    });
});

document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    document.querySelectorAll('.staff-shell.sidebar-open').forEach((shell) => {
        shell.classList.remove('sidebar-open');
        const button = shell.querySelector('.staff-menu-button');
        if (button) button.setAttribute('aria-expanded', 'false');
    });
});

document.querySelectorAll('.client-workspace-menu-button').forEach((button) => {
    button.addEventListener('click', () => {
        const shell = button.closest('.client-workspace-shell');
        if (!shell) return;
        if (window.matchMedia('(max-width: 760px)').matches) {
            shell.classList.toggle('sidebar-open');
            button.setAttribute('aria-expanded', shell.classList.contains('sidebar-open'));
        } else {
            shell.classList.toggle('sidebar-collapsed');
            button.setAttribute('aria-expanded', !shell.classList.contains('sidebar-collapsed'));
        }
    });
});

const syncClientNavigation = () => {
    document.querySelectorAll('.client-workspace-shell').forEach((shell) => {
        const button = shell.querySelector('.client-workspace-menu-button');
        if (!button) return;
        if (window.matchMedia('(max-width: 760px)').matches) {
            shell.classList.remove('sidebar-collapsed');
            button.setAttribute('aria-expanded', shell.classList.contains('sidebar-open'));
        } else {
            shell.classList.remove('sidebar-open');
            button.setAttribute('aria-expanded', !shell.classList.contains('sidebar-collapsed'));
        }
    });
};

syncClientNavigation();
window.addEventListener('resize', syncClientNavigation);

document.querySelectorAll('.client-workspace-nav a').forEach((link) => {
    link.addEventListener('click', () => {
        const shell = link.closest('.client-workspace-shell');
        const button = shell && shell.querySelector('.client-workspace-menu-button');
        if (shell && window.matchMedia('(max-width: 760px)').matches) {
            shell.classList.remove('sidebar-open');
            if (button) button.setAttribute('aria-expanded', 'false');
        }
    });
});

document.querySelectorAll('.client-workspace-shell').forEach((shell) => {
    shell.addEventListener('click', (event) => {
        if (
            event.target === shell
            && window.matchMedia('(max-width: 760px)').matches
            && shell.classList.contains('sidebar-open')
        ) {
            shell.classList.remove('sidebar-open');
            const button = shell.querySelector('.client-workspace-menu-button');
            if (button) button.setAttribute('aria-expanded', 'false');
        }
    });
});

document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    document.querySelectorAll('.client-workspace-shell.sidebar-open').forEach((shell) => {
        shell.classList.remove('sidebar-open');
        const button = shell.querySelector('.client-workspace-menu-button');
        if (button) button.setAttribute('aria-expanded', 'false');
    });
});

const dashboardThemeControls = document.querySelectorAll('[data-dashboard-theme-toggle]');
const updateDashboardThemeControls = () => {
    const isDark = document.documentElement.dataset.dashboardTheme === 'dark';
    dashboardThemeControls.forEach((button) => {
        const label = button.querySelector('[data-theme-label]');
        const icon = button.querySelector('[data-theme-icon]');
        const action = isDark ? 'Switch to light mode' : 'Switch to dark mode';
        button.setAttribute('aria-label', action);
        button.setAttribute('aria-pressed', isDark ? 'true' : 'false');
        button.setAttribute('title', action);
        if (label) label.textContent = isDark ? 'Light mode' : 'Dark mode';
        if (icon) icon.textContent = isDark ? '☼' : '◐';
    });
};

dashboardThemeControls.forEach((button) => {
    button.addEventListener('click', () => {
        const nextTheme = document.documentElement.dataset.dashboardTheme === 'dark'
            ? 'light'
            : 'dark';
        document.documentElement.dataset.dashboardTheme = nextTheme;
        try {
            localStorage.setItem('nexora-dashboard-theme', nextTheme);
        } catch (error) {
            console.warn('Dashboard theme preference could not be saved.', error);
        }
        updateDashboardThemeControls();
    });
});

updateDashboardThemeControls();
