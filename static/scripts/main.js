/**
 * Script para hacer responsivo el sidebar en dispositivos móviles
 * Funcionalidad: Toggle sidebar al hacer click en el botón hamburguesa
 * Incluye efectos visuales creativos y animaciones
 */

document.addEventListener('DOMContentLoaded', function() {
    const toggleBtn = document.getElementById('toggle-sidebar');
    const sidebar = document.getElementById('sidebar');
    const mainContent = document.getElementById('main-content');

    if (!sidebar) return; // nada que hacer si no existe

    // animación inicial suave en escritorio
    if (window.innerWidth > 768) {
        sidebar.style.animation = 'slideInLeft 0.45s ease-out';
    }

    // Establecer aria-expanded por defecto
    if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'false');

    const setIconTo = (name) => {
        if (!toggleBtn) return;
        const icon = toggleBtn.querySelector('i');
        if (!icon) return;
        icon.classList.remove('fa-bars', 'fa-xmark');
        icon.classList.add(name);
    };

    const closeSidebar = () => {
        sidebar.classList.remove('active');
        setIconTo('fa-bars');
        if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'false');
    };

    const openSidebar = () => {
        sidebar.classList.add('active');
        setIconTo('fa-xmark');
        if (toggleBtn) toggleBtn.setAttribute('aria-expanded', 'true');
    };

    if (toggleBtn) {
        toggleBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            if (sidebar.classList.contains('active')) closeSidebar();
            else openSidebar();
        });

        // teclado para accesibilidad
        toggleBtn.addEventListener('keydown', function(e){
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                toggleBtn.click();
            }
        });
    }

    if (mainContent) {
        mainContent.addEventListener('click', function() {
            if (window.innerWidth <= 768) closeSidebar();
        });
    }

    const sidebarLinks = document.querySelectorAll('.sidebar-link');
    sidebarLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            if (window.innerWidth <= 768) closeSidebar();
            createRipple(e);
        });
    });

    function createRipple(event) {
        const button = event.currentTarget;
        if (!button) return;
        const ripple = document.createElement('span');
        const rect = button.getBoundingClientRect();
        const size = Math.max(rect.width, rect.height);
        const x = (event.clientX || rect.left + rect.width/2) - rect.left - size / 2;
        const y = (event.clientY || rect.top + rect.height/2) - rect.top - size / 2;

        ripple.style.width = ripple.style.height = size + 'px';
        ripple.style.left = x + 'px';
        ripple.style.top = y + 'px';
        ripple.className = 'ripple';
        ripple.style.cssText = `position:absolute;width:${size}px;height:${size}px;left:${x}px;top:${y}px;background:rgba(100,200,255,0.6);border-radius:50%;pointer-events:none;animation:rippleEffect 0.6s ease-out;`;

        button.style.position = button.style.position || 'relative';
        button.style.overflow = 'hidden';
        button.appendChild(ripple);

        setTimeout(() => ripple.remove(), 650);
    }

    window.addEventListener('resize', function() {
        if (window.innerWidth > 768) closeSidebar();
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && window.innerWidth <= 768) closeSidebar();
    });

    // Overlay manejado si es móvil
    let overlay = document.querySelector('.sidebar-overlay');
    if (window.innerWidth <= 768) {
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.className = 'sidebar-overlay';
            document.body.appendChild(overlay);
        }

        const updateOverlay = () => {
            if (!overlay) return;
            if (sidebar.classList.contains('active')) {
                overlay.style.display = 'block';
                overlay.style.animation = 'fadeIn 0.28s ease-out';
            } else {
                overlay.style.animation = 'fadeOut 0.28s ease-out';
                setTimeout(() => { if (overlay) overlay.style.display = 'none'; }, 280);
            }
        };

        overlay.addEventListener('click', () => { closeSidebar(); updateOverlay(); });

        const observer = new MutationObserver(updateOverlay);
        observer.observe(sidebar, { attributes: true, attributeFilter: ['class'] });
    }

    const logoSidebar = document.querySelector('.logo-sidebar');
    if (logoSidebar) logoSidebar.addEventListener('click', () => window.scrollTo({ top: 0, behavior: 'smooth' }));

});
