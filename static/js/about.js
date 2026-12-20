(() => {
    const revealElements = document.querySelectorAll('.about-reveal');
    const counters = document.querySelectorAll('[data-about-counter]');
    const processSteps = document.querySelectorAll('[data-process-step]');
    const processTitle = document.querySelector('[data-process-title]');
    const processCopy = document.querySelector('[data-process-copy]');
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const reveal = (element) => element.classList.add('is-visible');
    const animateCounter = (element) => {
        const target = Number(element.dataset.aboutCounter);
        if (!Number.isFinite(target)) {
            return;
        }

        if (reduceMotion) {
            element.textContent = String(target);
            return;
        }

        const duration = 700;
        const start = performance.now();
        const update = (now) => {
            const progress = Math.min((now - start) / duration, 1);
            const easedProgress = 1 - (1 - progress) ** 3;
            element.textContent = String(Math.round(target * easedProgress));
            if (progress < 1) {
                window.requestAnimationFrame(update);
            }
        };
        window.requestAnimationFrame(update);
    };

    if (reduceMotion || !('IntersectionObserver' in window)) {
        revealElements.forEach(reveal);
        counters.forEach(animateCounter);
    } else {
        const observer = new IntersectionObserver((entries, currentObserver) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) {
                    return;
                }

                reveal(entry.target);
                if (entry.target.matches('[data-about-counter]')) {
                    animateCounter(entry.target);
                }
                currentObserver.unobserve(entry.target);
            });
        }, { threshold: 0.18, rootMargin: '0px 0px -32px 0px' });

        revealElements.forEach((element) => observer.observe(element));
        counters.forEach((element) => observer.observe(element));
    }

    processSteps.forEach((step) => {
        step.addEventListener('click', () => {
            processSteps.forEach((item) => {
                const active = item === step;
                item.classList.toggle('is-active', active);
                item.setAttribute('aria-pressed', String(active));
            });

            if (processTitle && processCopy) {
                processTitle.textContent = step.dataset.title;
                processCopy.textContent = step.dataset.copy;
            }
        });
    });
})();
