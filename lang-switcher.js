/**
 * Shared language switcher: one globe button, EN / FR / AR dropdown.
 * No flags. The switcher sits next to the menu trigger (injected before it).
 */
(function () {
  'use strict';

  const PAGES = {
    index: 'index.html',
    solution: 'solution.html',
    pricing: 'pricing.html',
    about: 'about.html',
    contact: 'contact.html',
    partners: 'partners.html',
    faq: 'faq.html',
    engineering: 'engineering.html',
    'getting-started': 'getting-started.html',
    'build-or-buy': 'build-or-buy.html',
    sandbox: 'sandbox.html',
    demo: 'demo.html',
    'verified-behavior': 'verified-behavior.html',
    'user-guide': 'user-guide.html',
    policies: 'policies.html'
  };

  const LANGUAGES = [
    { code: 'en', label: 'English' },
    { code: 'fr', label: 'Français' },
    { code: 'ar', label: 'العربية' }
  ];

  function languageUrl(targetLanguage, currentPage, currentLanguage) {
    const file = PAGES[currentPage] || 'index.html';
    if (currentLanguage === 'en') {
      return targetLanguage === 'en' ? file : targetLanguage + '/' + file;
    }
    if (targetLanguage === 'en') return '../' + file;
    if (targetLanguage === currentLanguage) return file;
    return '../' + targetLanguage + '/' + file;
  }

  function init() {
    const switcher = document.querySelector('.lang-switcher');
    if (!switcher) return;
    const trigger = switcher.querySelector('.lang-trigger');
    const dropdown = switcher.querySelector('.lang-dropdown');
    if (!trigger || !dropdown) return;

    const currentLanguage = document.documentElement.lang || 'en';
    const currentPage = switcher.dataset.page || 'index';

    dropdown.innerHTML = '';
    for (const language of LANGUAGES) {
      const link = document.createElement('a');
      link.href = languageUrl(language.code, currentPage, currentLanguage);
      link.setAttribute('role', 'option');
      if (language.code === currentLanguage) link.setAttribute('aria-selected', 'true');
      link.textContent = language.label;
      dropdown.append(link);
    }

    function close() {
      switcher.classList.remove('open');
      trigger.setAttribute('aria-expanded', 'false');
    }

    trigger.addEventListener('click', function (event) {
      event.stopPropagation();
      const open = switcher.classList.toggle('open');
      trigger.setAttribute('aria-expanded', String(open));
    });
    dropdown.addEventListener('click', function (event) { event.stopPropagation(); });
    document.addEventListener('click', close);
    switcher.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        close();
        trigger.focus();
      }
    });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
