/* ============================================================================
   YojanaMitra AI — Shared App Controller (i18n, Nav, GSAP, 3D Tilt, Ring)
   ============================================================================ */
window.YM = (() => {
  const prefersReduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let currentLang = document.body.dataset.lang || 'en';
  let dict = {};

  function toast(msg) {
    const el = document.getElementById('toast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove('show'), 3200);
  }

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function loadTranslations(lang) {
    try {
      const res = await fetch(`/i18n/${lang}.json`);
      if (res.ok) dict = await res.json();
    } catch (_) {
      dict = {};
    }
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.dataset.i18n;
      if (dict[key]) el.textContent = dict[key];
    });
    document.documentElement.lang = lang;
    document.body.dataset.lang = lang;
    document.querySelectorAll('[data-set-lang]').forEach((b) => {
      b.classList.toggle('active', b.dataset.setLang === lang);
    });
  }

  function t(key, fallback) {
    return dict[key] || fallback || key;
  }

  async function apiFetch(url, options = {}) {
    let res;
    try {
      res = await fetch(url, options);
    } catch (_) {
      return {
        ok: false,
        status: 0,
        data: null,
        error: 'Network error: could not reach the server. Please check your connection and try again.',
      };
    }

    const contentType = (res.headers.get('content-type') || '').toLowerCase();
    let data = null;
    if (contentType.includes('application/json')) {
      try {
        data = await res.json();
      } catch (_) {
        data = null;
      }
    }

    if (!data) {
      let rawText = '';
      try {
        rawText = (await res.text()).trim();
      } catch (_) {
        rawText = '';
      }
      const preview = rawText ? rawText.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 140) : '';
      return {
        ok: false,
        status: res.status,
        data: null,
        error: preview
          ? `Server error (HTTP ${res.status}): ${preview}`
          : `Server returned an unexpected non-JSON response (HTTP ${res.status}). Check /api/health.`,
      };
    }

    if (!res.ok || data.ok === false) {
      return {
        ok: false,
        status: res.status,
        data,
        error: data.error || `Request failed (HTTP ${res.status}).`,
      };
    }

    return { ok: true, status: res.status, data, error: null };
  }

  async function setLanguage(lang) {
    currentLang = lang;
    await apiFetch('/api/lang', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lang }),
    });
    await loadTranslations(lang);
    document.dispatchEvent(new CustomEvent('ym:lang-changed', { detail: { lang } }));
    toast(lang === 'hi' ? 'भाषा बदली गई: हिन्दी' : lang === 'mr' ? 'भाषा बदलली: मराठी' : 'Language set to English');
  }

  function getLang() {
    return currentLang;
  }

  function animateRing(circleEl, labelEl, score) {
    if (!circleEl) return;
    const radius = 62;
    const circumference = 2 * Math.PI * radius;
    const clamped = Math.max(0, Math.min(100, Number(score) || 0));
    const targetOffset = circumference - (clamped / 100) * circumference;

    circleEl.style.strokeDasharray = `${circumference}`;
    circleEl.style.stroke = clamped >= 75 ? '#22c55e' : clamped >= 45 ? '#ff9933' : '#f43f5e';

    if (prefersReduced) {
      circleEl.style.strokeDashoffset = `${targetOffset}`;
      if (labelEl) labelEl.textContent = `${clamped}%`;
      return;
    }

    circleEl.style.transition = 'stroke-dashoffset 850ms cubic-bezier(0.22, 1, 0.36, 1)';
    requestAnimationFrame(() => {
      circleEl.style.strokeDashoffset = `${targetOffset}`;
    });
    if (labelEl) {
      const start = performance.now();
      const dur = 750;
      const tick = (now) => {
        const p = Math.min(1, (now - start) / dur);
        labelEl.textContent = `${Math.round(clamped * (1 - Math.pow(1 - p, 3)))}%`;
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }
  }

  function bindTiltCards(root = document) {
    if (prefersReduced || window.matchMedia('(pointer: coarse)').matches) return;
    root.querySelectorAll('.tilt-card').forEach((card) => {
      if (card._tiltBound) return;
      card._tiltBound = true;
      card.addEventListener('mousemove', (e) => {
        const r = card.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5;
        const y = (e.clientY - r.top) / r.height - 0.5;
        card.style.transform = `perspective(900px) rotateX(${(-y * 5.5).toFixed(2)}deg) rotateY(${(x * 6.5).toFixed(2)}deg) translateY(-2px)`;
      });
      card.addEventListener('mouseleave', () => {
        card.style.transform = '';
      });
    });
  }

  function initScrollAnimations() {
    if (prefersReduced || !window.gsap) return;
    try {
      if (window.ScrollTrigger) gsap.registerPlugin(ScrollTrigger);
      document.querySelectorAll('.gsap-reveal').forEach((el) => {
        gsap.fromTo(
          el,
          { opacity: 0, y: 20 },
          {
            opacity: 1,
            y: 0,
            duration: 0.6,
            ease: 'power2.out',
            scrollTrigger: window.ScrollTrigger
              ? { trigger: el, start: 'top 88%', once: true }
              : undefined,
          }
        );
      });
    } catch (_) {
      /* graceful no-op if CDN blocked */
    }
  }

  function statusBadge(status) {
    const map = {
      eligible: ['badge-eligible', t('status_eligible', 'Eligible')],
      potentially_eligible: ['badge-potentially_eligible', t('status_potentially_eligible', 'Info Missing / Verify')],
      not_eligible: ['badge-not_eligible', t('status_not_eligible', 'Not Eligible')],
      met: ['badge-met', t('rule_met', 'Met')],
      not_met: ['badge-not_met', t('rule_not_met', 'Not Met')],
      missing: ['badge-missing', t('rule_missing', 'Information Missing')],
      verified: ['badge-verified', 'Verified'],
      partial: ['badge-partial', 'Portal Verify'],
      unverified: ['badge-unverified', 'Unverified'],
    };
    const [cls, label] = map[status] || ['badge-central', status];
    return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
  }

  document.addEventListener('DOMContentLoaded', async () => {
    await loadTranslations(currentLang);

    // Language toggle buttons
    document.querySelectorAll('[data-set-lang]').forEach((btn) => {
      btn.addEventListener('click', () => setLanguage(btn.dataset.setLang));
    });

    // Mobile nav toggle
    const toggle = document.getElementById('navToggle');
    const links = document.getElementById('navLinks');
    if (toggle && links) {
      toggle.addEventListener('click', () => {
        const open = links.classList.toggle('open');
        toggle.setAttribute('aria-expanded', String(open));
      });
    }

    bindTiltCards();
    initScrollAnimations();
  });

  return { toast, escapeHtml, t, getLang, setLanguage, apiFetch, animateRing, bindTiltCards, statusBadge, prefersReduced };
})();
