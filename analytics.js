'use strict';
(() => {
  const id = 'G-2TW1D5FQ9Y';
  const key = 'leantrace-analytics-choice-v1';
  const lifetime = 180 * 24 * 60 * 60 * 1000;
  const language = document.documentElement?.lang || 'en';
  const copy = {
    en: {
      title: 'Your analytics choice.',
      body: 'May we use Google Analytics to measure page visits and successful contact requests? Optional analytics stays off until you accept.',
      learn: 'Learn more', accept: 'Accept', refuse: 'Refuse', settings: 'Analytics preferences'
    },
    fr: {
      title: 'Votre choix analytique.',
      body: "Pouvons-nous utiliser Google Analytics pour mesurer les visites et les demandes de contact réussies ? L'analyse optionnelle reste désactivée tant que vous n'acceptez pas.",
      learn: 'En savoir plus', accept: 'Accepter', refuse: 'Refuser', settings: 'Préférences analytiques'
    },
    ar: {
      title: 'اختيارك للتحليلات.',
      body: 'هل نستخدم Google Analytics لقياس زيارات الصفحات وطلبات الاتصال الناجحة؟ تبقى التحليلات الاختيارية معطّلة حتى الموافقة.',
      learn: 'اعرف المزيد', accept: 'أوافق', refuse: 'أرفض', settings: 'تفضيلات التحليلات'
    }
  }[language] || {
    title: 'Your analytics choice.',
    body: 'May we use Google Analytics to measure page visits and successful contact requests? Optional analytics stays off until you accept.',
    learn: 'Learn more', accept: 'Accept', refuse: 'Refuse', settings: 'Analytics preferences'
  };
  const policyHref = language === 'en' ? '/policies.html#analytics' : '/' + language + '/policies.html#analytics';
  let accepted = false;
  let loaded = false;
  let previousFocus;
  const production = location.hostname === 'leantrace.org' || location.hostname === 'www.leantrace.org';

  function readChoice() {
    try {
      const choice = JSON.parse(localStorage.getItem(key));
      return choice && ['accepted', 'refused'].includes(choice.value) &&
        Number.isFinite(choice.at) && choice.at <= Date.now() && Date.now() - choice.at < lifetime
        ? choice.value : null;
    } catch { return null; }
  }

  function clearCookies() {
    for (const cookie of document.cookie.split(';')) {
      const name = cookie.trim().split('=')[0];
      if (name !== '_ga' && !name.startsWith('_ga_')) continue;
      for (const domain of ['', '; Domain=leantrace.org', '; Domain=.leantrace.org']) {
        document.cookie = `${name}=; Max-Age=0; Path=/${domain}; SameSite=Lax; Secure`;
      }
    }
  }

  function start() {
    if (!production || loaded) return;
    loaded = true;
    window['ga-disable-' + id] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('consent', 'default', {
      analytics_storage: 'granted', ad_storage: 'denied',
      ad_user_data: 'denied', ad_personalization: 'denied',
    });
    window.gtag('js', new Date());
    window.gtag('config', id, {
      send_page_view: false, allow_google_signals: false,
      allow_ad_personalization_signals: false, cookie_expires: 15552000,
      cookie_update: false, ignore_referrer: true,
      page_location: location.origin + location.pathname,
      page_referrer: '',
    });
    window.gtag('event', 'page_view', {
      page_location: location.origin + location.pathname, page_referrer: '',
    });
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
    document.head.append(script);
  }

  const banner = document.createElement('section');
  banner.className = 'analytics-consent';
  banner.setAttribute('role', 'region');
  banner.setAttribute('aria-labelledby', 'analytics-consent-title');
  banner.innerHTML = `<div><h2 id="analytics-consent-title">${copy.title}</h2><p>${copy.body} <a href="${policyHref}">${copy.learn}</a></p></div><div class="analytics-consent-actions"><button type="button" data-choice="accepted">${copy.accept}</button><button type="button" data-choice="refused">${copy.refuse}</button></div>`;

  function choose(value) {
    accepted = value === 'accepted';
    try { localStorage.setItem(key, JSON.stringify({ value, at: Date.now() })); } catch { /* Current-page choice still applies. */ }
    banner.hidden = true;
    if (accepted) start();
    else {
      window['ga-disable-' + id] = true;
      clearCookies();
      if (loaded) { location.reload(); return; }
    }
    if (previousFocus) previousFocus.focus();
  }

  banner.querySelectorAll('[data-choice]').forEach(button => {
    button.addEventListener('click', () => choose(button.dataset.choice));
  });
  document.body.append(banner);

  const settings = document.createElement('button');
  settings.type = 'button';
  settings.className = 'analytics-settings';
  settings.textContent = copy.settings;
  settings.addEventListener('click', () => {
    previousFocus = document.activeElement;
    banner.hidden = false;
    banner.querySelector('button').focus();
  });
  (document.querySelector('footer') || document.body).append(settings);

  const choice = readChoice();
  accepted = choice === 'accepted';
  banner.hidden = choice !== null;
  window['ga-disable-' + id] = !accepted;
  if (accepted) start();
  else clearCookies();
  window.addEventListener('storage', event => {
    if (event.key === key) location.reload();
  });
  document.addEventListener('leantrace:contact-success', () => {
    if (!accepted || readChoice() === 'refused' || !production || !window.gtag) return;
    window.gtag('event', 'generate_lead', {
      form_id: 'contact-form', page_location: location.origin + location.pathname,
      page_referrer: '',
    });
  });
})();
