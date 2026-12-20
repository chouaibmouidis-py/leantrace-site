import { searchFaq } from './faq-search.mjs';

/** Open a linked FAQ answer when its stable source anchor is followed. */
function revealFaqAnswer() {
  const target = document.getElementById(location.hash.slice(1));
  if (target?.tagName === 'DETAILS') target.open = true;
}
revealFaqAnswer();
window.addEventListener('hashchange', revealFaqAnswer);

const mascot = `<svg class="lt-mimi" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30" fill="#254f38"/><path d="M32 17V9" stroke="#d4edb4" stroke-width="3"/><circle cx="32" cy="8" r="4" fill="#d4edb4"/><rect x="12" y="18" width="40" height="31" rx="12" fill="#b8e5c7"/><path d="M10 29v10m44-10v10" stroke="#b8e5c7" stroke-width="4" stroke-linecap="round"/><g class="lt-mimi-eye" fill="#173b28"><circle cx="24" cy="30" r="3"/><circle cx="40" cy="30" r="3"/></g><path d="m22 41 10-3 10-6" stroke="#265839" stroke-width="2" fill="none"/><g fill="#265839"><circle cx="22" cy="41" r="2.5"/><circle cx="32" cy="38" r="2.5"/><circle cx="42" cy="32" r="2.5"/></g></svg>`;
const launcher = document.createElement('button');
launcher.className = 'lt-assistant-launcher';
launcher.type = 'button';
launcher.id = 'lt-assistant-launcher';
launcher.setAttribute('aria-label', 'Open LeanTrace FAQ assistant');
launcher.setAttribute('aria-controls', 'lt-assistant');
launcher.setAttribute('aria-expanded', 'false');
launcher.innerHTML = mascot + '<span>Ask LeanTrace</span>';

const panel = document.createElement('dialog');
panel.id = 'lt-assistant';
panel.className = 'lt-assistant';
panel.setAttribute('aria-labelledby', 'lt-assistant-title');
panel.innerHTML = `<div class="lt-assistant-top"><div><h2 class="lt-assistant-title" id="lt-assistant-title">LeanTrace guide</h2><p>Answers from our FAQ</p></div><button class="lt-assistant-close" type="button" aria-label="Close FAQ assistant">×</button></div><div class="lt-assistant-body"><p>What would you like to know about LeanTrace?</p><p class="lt-assistant-notice">Search in English or French. Answers quote our English FAQ.</p><div class="lt-assistant-topics"><button class="lt-assistant-topic" type="button" data-question="Can I connect my own sources without server access?">Connect a source</button><button class="lt-assistant-topic" type="button" data-question="What are the subscription prices?">Plans &amp; pricing</button><button class="lt-assistant-topic" type="button" data-question="Can Gold updates run automatically?">Automatic publication</button><button class="lt-assistant-topic" type="button" data-question="What exactly does the Gold SHA-256 identify?">File fingerprints</button></div><div class="lt-assistant-log" role="log" aria-live="polite" aria-relevant="additions" aria-label="FAQ search results"></div></div><form class="lt-assistant-form"><label class="lt-assistant-label" for="lt-assistant-query">Your question</label><input class="lt-assistant-input" id="lt-assistant-query" name="question" maxlength="300" required placeholder="Ask about LeanTrace…" autocomplete="off"><button class="lt-assistant-send" type="submit">Ask</button></form><p class="lt-assistant-foot"><a href="faq.html">Browse the FAQ</a> · <a href="contact.html">Talk to LeanTrace</a></p>`;
document.body.append(launcher, panel);

const input = panel.querySelector('input');
const form = panel.querySelector('form');
const send = panel.querySelector('.lt-assistant-send');
const log = panel.querySelector('.lt-assistant-log');
const body = panel.querySelector('.lt-assistant-body');
let knowledge;
let busy = false;

/** Load one same-origin FAQ snapshot only when the visitor uses the assistant. */
async function loadFaq() {
  if (knowledge) return knowledge;
  const response = await fetch(new URL('./faq-index.json', import.meta.url));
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

/** Show a source link only to a generated answer anchor on the local FAQ page. */
function sourceLink(entry, label = 'Read this answer in the FAQ →') {
  const link = document.createElement('a');
  link.className = 'lt-assistant-source';
  link.href = 'faq.html#' + encodeURIComponent(entry.id);
  link.textContent = label;
  return link;
}

/** Retrieve a FAQ answer, retaining its exact wording and source reference. */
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
      const block = message('No matching FAQ answer found. Try a product topic, browse the FAQ or send your question to LeanTrace.');
      const link = document.createElement('a');
      link.href = 'contact.html';
      link.className = 'lt-assistant-source';
      link.textContent = 'Ask LeanTrace directly →';
      block.append(link);
    } else {
      const top = results[0].entry;
      const block = message(top.question);
      block.firstElementChild.className = 'lt-assistant-answer-title';
      for (const text of top.answer.split('\n\n')) {
        const paragraph = document.createElement('p');
        paragraph.textContent = text;
        block.append(paragraph);
      }
      block.append(sourceLink(top));
      const related = results.slice(1).filter(result => result.score >= results[0].score * .65);
      if (related.length) {
        const list = document.createElement('div');
        list.className = 'lt-assistant-related';
        for (const result of related) list.append(sourceLink(result.entry, result.entry.question));
        block.append(list);
      }
    }
  } catch {
    message('The FAQ could not be loaded. Open the FAQ page or contact LeanTrace using the links below.');
  } finally {
    busy = false;
    send.disabled = false;
    form.removeAttribute('aria-busy');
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
for (const topic of panel.querySelectorAll('[data-question]')) topic.addEventListener('click', () => ask(topic.dataset.question));
