import { searchFaq } from './faq-search.mjs?v=20261224c';

const language = document.documentElement?.lang || 'en';
const copy = {
  en: {
    launcher: 'Ask LeanTrace',
    launcherAria: 'Open LeanTrace FAQ assistant',
    title: 'LeanTrace guide',
    subtitle: 'Answers from our FAQ',
    intro: 'What would you like to know about LeanTrace?',
    notice: 'Search in English or French. Answers quote our English FAQ.',
    topics: [
      ['faq-can-i-connect-my-own-sources-without-server-access', 'Connect a source'],
      ['faq-what-are-the-subscription-prices', 'Plans & pricing'],
      ['faq-can-gold-updates-run-automatically', 'Automatic publication'],
      ['faq-what-exactly-does-the-gold-sha-256-identify', 'File fingerprints'],
    ],
    question: 'Your question',
    placeholder: 'Ask about LeanTrace…',
    send: 'Ask',
    browse: 'Browse the FAQ',
    contact: 'Talk to LeanTrace',
    source: 'Read this answer in the FAQ →',
    direct: 'Ask LeanTrace directly →',
    none: 'No matching FAQ answer found. Try a product topic, browse the FAQ or send your question to LeanTrace.',
    unavailable: 'The FAQ could not be loaded. Open the FAQ page or contact LeanTrace using the links below.',
    closeAria: 'Close FAQ assistant',
    resultsAria: 'FAQ search results'
  },
  fr: {
    launcher: 'Demander à LeanTrace',
    launcherAria: 'Ouvrir l’assistant FAQ LeanTrace',
    title: 'Guide LeanTrace',
    subtitle: 'Réponses de notre FAQ',
    intro: 'Que voulez-vous savoir sur LeanTrace ?',
    notice: 'Recherchez en français. Les réponses citent notre FAQ française.',
    topics: [
      ['faq-can-i-connect-my-own-sources-without-server-access', 'Connecter une source'],
      ['faq-what-are-the-subscription-prices', 'Formules et tarifs'],
      ['faq-can-gold-updates-run-automatically', 'Publication automatique'],
      ['faq-what-exactly-does-the-gold-sha-256-identify', 'Empreintes de fichiers'],
    ],
    question: 'Votre question',
    placeholder: 'Posez une question sur LeanTrace…',
    send: 'Envoyer',
    browse: 'Parcourir la FAQ',
    contact: 'Contacter LeanTrace',
    source: 'Lire cette réponse dans la FAQ →',
    direct: 'Contacter LeanTrace directement →',
    none: 'Aucune réponse correspondante. Essayez un sujet produit, parcourez la FAQ ou envoyez votre question à LeanTrace.',
    unavailable: 'La FAQ n’a pas pu être chargée. Ouvrez la page FAQ ou contactez LeanTrace avec les liens ci-dessous.',
    closeAria: 'Fermer l’assistant FAQ',
    resultsAria: 'Résultats de recherche dans la FAQ'
  },
  ar: {
    launcher: 'اسأل LeanTrace',
    launcherAria: 'افتح مساعد الأسئلة الشائعة LeanTrace',
    title: 'دليل LeanTrace',
    subtitle: 'إجابات من الأسئلة الشائعة',
    intro: 'ماذا تريد أن تعرف عن LeanTrace؟',
    notice: 'ابحث بالعربية. الإجابات تقتبس الأسئلة الشائعة العربية.',
    topics: [
      ['faq-can-i-connect-my-own-sources-without-server-access', 'اتصال بمصدر'],
      ['faq-what-are-the-subscription-prices', 'الخطط والأسعار'],
      ['faq-can-gold-updates-run-automatically', 'النشر التلقائي'],
      ['faq-what-exactly-does-the-gold-sha-256-identify', 'بصمات الملفات'],
    ],
    question: 'سؤالك',
    placeholder: 'اسأل عن LeanTrace…',
    send: 'اسأل',
    browse: 'تصفّح الأسئلة الشائعة',
    contact: 'اتصل بـ LeanTrace',
    source: 'اقرأ هذه الإجابة في الأسئلة الشائعة ←',
    direct: 'اسأل LeanTrace مباشرة ←',
    none: 'لا توجد إجابة مطابقة. جرّب موضوعًا عن المنتج أو تصفّح الأسئلة الشائعة أو أرسل سؤالك إلى LeanTrace.',
    unavailable: 'تعذّر تحميل الأسئلة الشائعة. افتح صفحتها أو اتصل بـ LeanTrace من الروابط أدناه.',
    closeAria: 'إغلاق مساعد الأسئلة الشائعة',
    resultsAria: 'نتائج البحث في الأسئلة الشائعة'
  }
}[language] || null;

if (copy) {
  /** Open a linked FAQ answer when its stable source anchor is followed. */
  function revealFaqAnswer() {
    const target = document.getElementById(location.hash.slice(1));
    if (target?.tagName === 'DETAILS') target.open = true;
  }
  revealFaqAnswer();
  window.addEventListener('hashchange', revealFaqAnswer);

  // Pages are served from their own language folder, so links stay relative.
  const localizedPath = file => file;
  const faqIndexUrl = (language === 'en' ? './faq-index.json' : `./faq-index-${language}.json`) + '?v=20261225commercial';

  const mascot = `<svg class="lt-mimi" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30" fill="#254f38"/><path d="M32 17V9" stroke="#d4edb4" stroke-width="3"/><circle cx="32" cy="8" r="4" fill="#d4edb4"/><rect x="12" y="18" width="40" height="31" rx="12" fill="#b8e5c7"/><path d="M10 29v10m44-10v10" stroke="#b8e5c7" stroke-width="4" stroke-linecap="round"/><g class="lt-mimi-eye" fill="#173b28"><circle cx="24" cy="30" r="3"/><circle cx="40" cy="30" r="3"/></g><path d="m22 41 10-3 10-6" stroke="#265839" stroke-width="2" fill="none"/><g fill="#265839"><circle cx="22" cy="41" r="2.5"/><circle cx="32" cy="38" r="2.5"/><circle cx="42" cy="32" r="2.5"/></g></svg>`;
  const topicButtons = copy.topics.map(([id, label]) =>
    `<button class="lt-assistant-topic" type="button" data-topic-id="${id}">${label}</button>`).join('');

  const launcher = document.createElement('button');
  launcher.className = 'lt-assistant-launcher';
  launcher.type = 'button';
  launcher.id = 'lt-assistant-launcher';
  launcher.setAttribute('aria-label', copy.launcherAria);
  launcher.setAttribute('aria-controls', 'lt-assistant');
  launcher.setAttribute('aria-expanded', 'false');
  launcher.innerHTML = mascot + `<span>${copy.launcher}</span>`;

  const panel = document.createElement('dialog');
  panel.id = 'lt-assistant';
  panel.className = 'lt-assistant';
  panel.setAttribute('aria-labelledby', 'lt-assistant-title');
  panel.innerHTML = `<div class="lt-assistant-top"><div><h2 class="lt-assistant-title" id="lt-assistant-title">${copy.title}</h2><p>${copy.subtitle}</p></div><button class="lt-assistant-close" type="button" aria-label="${copy.closeAria}">×</button></div><div class="lt-assistant-body"><p>${copy.intro}</p><p class="lt-assistant-notice">${copy.notice}</p><div class="lt-assistant-topics">${topicButtons}</div><div class="lt-assistant-log" role="log" aria-live="polite" aria-relevant="additions" aria-label="${copy.resultsAria}"></div></div><form class="lt-assistant-form"><label class="lt-assistant-label" for="lt-assistant-query">${copy.question}</label><input class="lt-assistant-input" id="lt-assistant-query" name="question" maxlength="300" required placeholder="${copy.placeholder}" autocomplete="off"><button class="lt-assistant-send" type="submit">${copy.send}</button></form><p class="lt-assistant-foot"><a href="${localizedPath('faq.html')}">${copy.browse}</a> · <a href="${localizedPath('contact.html')}">${copy.contact}</a></p>`;
  document.body.append(launcher, panel);

  const input = panel.querySelector('input');
  const form = panel.querySelector('form');
  const send = panel.querySelector('.lt-assistant-send');
  const log = panel.querySelector('.lt-assistant-log');
  const body = panel.querySelector('.lt-assistant-body');
  let knowledge;
  let busy = false;

  /** Load the FAQ snapshot for the active language only when the assistant is used. */
  async function loadFaq() {
    if (knowledge) return knowledge;
    const response = await fetch(new URL(faqIndexUrl, import.meta.url));
    if (!response.ok) throw new Error('FAQ unavailable');
    const data = await response.json();
    if (!Array.isArray(data.entries)) throw new Error('Invalid FAQ');
    knowledge = data.entries;
    return knowledge;
  }

  /** Add plain text; visitor input and FAQ copy are never interpreted as markup. */
  function message(text, kind = 'answer') {
    const block = document.createElement('div');
    block.className = 'lt-assistant-message lt-assistant-' + kind;
    const paragraph = document.createElement('p');
    paragraph.textContent = text;
    block.append(paragraph);
    log.append(block);
    while (log.children.length > 12) log.firstElementChild.remove();
    return block;
  }

  function sourceLink(entry, label = copy.source) {
    const link = document.createElement('a');
    link.className = 'lt-assistant-source';
    link.href = localizedPath('faq.html') + '#' + encodeURIComponent(entry.id);
    link.textContent = label;
    return link;
  }

  function renderEntry(top) {
    const block = message(top.question);
    block.firstElementChild.className = 'lt-assistant-answer-title';
    for (const text of top.answer.split('\n\n')) {
      const paragraph = document.createElement('p');
      paragraph.textContent = text;
      block.append(paragraph);
    }
    block.append(sourceLink(top));
    return block;
  }

  async function ask(question) {
    question = question.trim();
    if (!question || question.length > 300 || busy) return;
    busy = true;
    send.disabled = true;
    form.setAttribute('aria-busy', 'true');
    message(question, 'question');
    input.value = '';
    try {
      const entries = await loadFaq();
      const results = searchFaq(question, entries);
      if (!results.length) {
        const block = message(copy.none);
        const link = document.createElement('a');
        link.href = localizedPath('contact.html');
        link.className = 'lt-assistant-source';
        link.textContent = copy.direct;
        block.append(link);
      } else {
        const block = renderEntry(results[0].entry);
        const related = results.slice(1).filter(result => result.score >= results[0].score * .65);
        if (related.length) {
          const list = document.createElement('div');
          list.className = 'lt-assistant-related';
          for (const result of related) list.append(sourceLink(result.entry, result.entry.question));
          block.append(list);
        }
      }
    } catch {
      message(copy.unavailable);
    } finally {
      busy = false;
      send.disabled = false;
      form.removeAttribute('aria-busy');
      body.scrollTop = body.scrollHeight;
      if (panel.open) input.focus();
    }
  }

  async function askById(id) {
    if (busy) return;
    busy = true;
    send.disabled = true;
    try {
      const entries = await loadFaq();
      const entry = entries.find(item => item.id === id);
      if (entry) renderEntry(entry);
      else message(copy.none);
    } catch {
      message(copy.unavailable);
    } finally {
      busy = false;
      send.disabled = false;
      body.scrollTop = body.scrollHeight;
      if (panel.open) input.focus();
    }
  }

  function close() {
    panel.close();
    launcher.setAttribute('aria-expanded', 'false');
    launcher.focus();
  }

  launcher.addEventListener('click', () => {
    if (panel.open) { close(); return; }
    panel.show();
    launcher.setAttribute('aria-expanded', 'true');
    input.focus();
  });
  panel.querySelector('.lt-assistant-close').addEventListener('click', close);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && panel.open) { event.preventDefault(); close(); }
  });
  form.addEventListener('submit', event => {
    event.preventDefault();
    if (form.reportValidity()) ask(input.value);
  });
  for (const topic of panel.querySelectorAll('[data-topic-id]')) {
    topic.addEventListener('click', () => askById(topic.dataset.topicId));
  }
}
