(() => {
    const card = document.querySelector('.identity-card');
    const details = document.getElementById('profile-details');

    // Without JavaScript or IntersectionObserver, the page remains a normal scrollable document.
    if (card && details && 'IntersectionObserver' in window) {
        const updateDetails = () => {
            details.classList.toggle('is-waiting', card.getBoundingClientRect().bottom > 0);
        };
        const observer = new IntersectionObserver(updateDetails, { threshold: 0 });
        observer.observe(card);
        updateDetails();
        window.addEventListener('pageshow', updateDetails);
        window.addEventListener('resize', updateDetails, { passive: true });
    }

    const area = document.getElementById('transfers-section');
    if (!area) return;

    let gesture = null;
    area.addEventListener('pointerdown', (event) => {
        if (event.pointerType !== 'touch' || !event.isPrimary || event.target.closest('a')) return;
        gesture = { x: event.clientX, y: event.clientY, id: event.pointerId };
    });
    area.addEventListener('pointerup', (event) => {
        if (!gesture || event.pointerId !== gesture.id) return;
        const dx = event.clientX - gesture.x;
        const dy = event.clientY - gesture.y;
        gesture = null;
        if (Math.abs(dx) < 70 || Math.abs(dx) < Math.abs(dy) * 1.2) return;
        const target = dx < 0 ? area.dataset.nextUrl : area.dataset.prevUrl;
        if (target) window.location.assign(target);
    });
    area.addEventListener('pointercancel', () => { gesture = null; });
    area.addEventListener('pointerleave', () => { gesture = null; });
})();
