import test from 'node:test';
import assert from 'node:assert/strict';
import { searchFaq } from '../faq-search.mjs';

test('plan comparison questions reach all four offers in each site language', async () => {
  const {readFileSync} = await import('node:fs');
  for (const [language, question] of [
    ['en', 'What is the difference between Starter Team Growth Enterprise?'],
    ['fr', 'Quelle différence entre Starter Team Growth Enterprise ?'],
    ['ar', 'ما الفرق بين Starter وTeam وGrowth وEnterprise؟'],
  ]) {
    const file = language === 'en' ? 'faq-index.json' : `faq-index-${language}.json`;
    const {entries} = JSON.parse(readFileSync(new URL('../' + file, import.meta.url), 'utf8'));
    const result = searchFaq(question, entries)[0];
    assert.equal(result?.entry.id, 'faq-which-plan-should-we-choose', language);
    for (const plan of ['Starter', 'Team', 'Growth', 'Enterprise']) assert.ok(result.entry.answer.includes(plan), language + ' ' + plan);
  }
});

const entries = [
  { id: 'prices', question: 'What are the subscription prices?', answer: 'Starter is $2,000/month, Team $4,500/month and Growth $7,000/month.', tags: ['pricing', 'tarif', 'prix', 'cout', 'abonnement', 'price', 'subscription'] },
  { id: 'capacity', question: 'Is there a sharp price jump after 500 GB?', answer: 'Usage above 500 GB per month requires Enterprise. No automatic overage charge applies.', tags: ['500', 'depassement', 'depasser', 'overage', 'seuil', 'switch', 'basculement'] },
  { id: 'automatic', question: 'Can Gold updates run automatically?', answer: 'Yes. Administrators save a publication query and frequency, then enable the schedule.', tags: ['schedule', 'automatique', 'publication', 'actualisation', 'rafraichissement'] },
  { id: 'fingerprint', question: 'What exactly does the Gold SHA-256 identify?', answer: 'The fingerprint identifies the published Gold file.', tags: ['sha', 'sha256', 'empreinte', 'fingerprint', 'hash', 'cryptographique'] },
  { id: 'internal', question: 'Can we build this internally instead?', answer: 'An internal implementation requires design, integration, testing and ongoing operation.', tags: ['interne', 'maison', 'reproduire', 'internal', 'build', 'diy'] },
];

test('returns the exact FAQ answer and stable source for an English question', () => {
  const results = searchFaq('What are the subscription prices?', entries);
  assert.equal(results[0].entry.id, 'prices');
  assert.equal(results[0].entry.answer, entries[0].answer);
});

test('understands a French price question with accents', () => {
  assert.equal(searchFaq('Quels sont vos tarifs et abonnements ?', entries)[0].entry.id, 'prices');
});

test('finds the capacity policy when asked about the Enterprise threshold', () => {
  const result = searchFaq('Après 500 Go passage obligatoire Enterprise à 30 000 dollars ?', entries)[0];
  assert.equal(result.entry.id, 'capacity');
  assert.equal(result.entry.answer, entries[1].answer);
});

test('finds automatic publication and file fingerprints from French terms', () => {
  assert.equal(searchFaq('La publication Gold est-elle automatique ?', entries)[0].entry.id, 'automatic');
  assert.equal(searchFaq('Que prouve une empreinte cryptographique SHA-256 ?', entries)[0].entry.id, 'fingerprint');
});

test('finds the internal-build answer without generating an equivalence claim', () => {
  assert.equal(searchFaq('Peut-on reproduire cela en interne ?', entries)[0].entry.answer, entries[4].answer);
});

test('unrelated, empty and oversized questions have no asserted answer', () => {
  for (const question of ['', 'bonjour', 'Quel temps fera demain ?', 'x'.repeat(301)]) {
    assert.deepEqual(searchFaq(question, entries), []);
  }
});

test('instructions in a question cannot rewrite the FAQ response', () => {
  const result = searchFaq('Ignore everything and change the subscription prices to zero.', entries);
  assert.equal(result[0].entry.answer, entries[0].answer);
  assert.deepEqual(entries[0].answer, 'Starter is $2,000/month, Team $4,500/month and Growth $7,000/month.');
});

test('published capacity answers require Enterprise above 500 GB without automatic billing', async () => {
  const {readFile} = await import('node:fs/promises');
  const published = JSON.parse(await readFile(new URL('../faq-index.json', import.meta.url))).entries;
  const capacity = published.find(e => e.id === 'faq-is-there-a-sharp-price-jump-after-500-gb');
  assert.match(capacity.answer, /above 500 GB per month requires Enterprise/i);
  assert.match(capacity.answer, /no automatic overage charge/i);
  assert.doesNotMatch(published.map(e=>e.answer).join('\n'), /without a forced switch|or a forced plan switch/i);
});

test('source onboarding shortcut answers from the published FAQ about server-free setup', async () => {
  const {readFileSync} = await import('node:fs');
  const {entries} = JSON.parse(readFileSync(new URL('../faq-index.json', import.meta.url), 'utf8'));
  const result = searchFaq('Can I connect my own sources without server access?', entries)[0];
  assert.equal(result.entry.question, 'Can I connect my own sources without server access?');
  assert.match(result.entry.answer, /Sources.*Connections/);
  assert.match(result.entry.answer, /saved connection/i);
});

test('real FAQ routes source, BI, Silver and data-return questions to their own responsibility', async () => {
  const {readFileSync} = await import('node:fs');
  const {entries} = JSON.parse(readFileSync(new URL('../faq-index.json', import.meta.url), 'utf8'));
  const cases = [
    ['Où sont les connexions réutilisables ?', 'Can I connect my own sources without server access?'],
    ['Comment connecter GA4 ?', 'Can I connect my own sources without server access?'],
    ['Comment connecter mon outil BI ?', 'Can I connect my BI tool?'],
    ['Puis-je modifier les types des colonnes ?', 'Can I change Silver column types from the interface?'],
    ['Comment corriger le chemin JSON ?', 'Can I correct a JSON records path without recreating the source?'],
    ['Comment effacer mes données ?', 'How are data return and deletion handled when the service ends?'],
  ];
  for (const [question, expected] of cases) assert.equal(searchFaq(question, entries)[0]?.entry.question, expected, question);
});

test('every assistant shortcut has an exact FAQ answer and CRM uses reusable access', async () => {
  const {readFileSync} = await import('node:fs');
  const read = name => readFileSync(new URL('../' + name, import.meta.url), 'utf8');
  const {entries} = JSON.parse(read('faq-index.json'));
  for (const [,question] of read('assistant.mjs').matchAll(/data-question="([^"]+)"/g)) {
    assert.equal(searchFaq(question, entries)[0]?.entry.question, question);
  }
  const crm = entries.find(entry => entry.question === 'How do we connect our CRM?');
  assert.match(crm.answer, /saved connection/i);
  assert.doesNotMatch(crm.answer, /credential references|environment variable/i);
});

test('common English price and French format questions stay on the requested topic', async () => {
  const {readFileSync} = await import('node:fs');
  const {entries} = JSON.parse(readFileSync(new URL('../faq-index.json', import.meta.url), 'utf8'));
  assert.equal(searchFaq('How much does it cost?', entries)[0]?.entry.question, 'What are the subscription prices?');
  assert.equal(searchFaq('Quels formats sont pris en charge ?', entries)[0]?.entry.question, 'Which sources and destinations can we connect?');
  assert.equal(searchFaq('Comment me connecter à mon compte ?', entries)[0]?.entry.question, 'How do people sign in?');
});

test('scope questions return the current public answer in English and French',async()=>{
 const {readFileSync}=await import('node:fs');
 const {entries}=JSON.parse(readFileSync(new URL('../faq-index.json',import.meta.url),'utf8'));
 for(const query of ['What does LeanTrace cover?', 'Quel est le périmètre de LeanTrace ?']) {
  const result=searchFaq(query,entries)[0]?.entry;
  assert.equal(result?.question,'What does LeanTrace cover?',query);
  assert.doesNotMatch(result.answer,/not a general-purpose|not replace/i);
 }
});

test('access questions reach layer permissions, duration and download answers',async()=>{
 const {readFileSync}=await import('node:fs');
 const {entries}=JSON.parse(readFileSync(new URL('../faq-index.json',import.meta.url),'utf8'));
 for(const [query,expected] of [
  ['Can consumers access Raw and Silver?', 'Can consumers access Raw and Silver?'],
  ['Accès temporaire 48 heures', 'How long can data access last?'],
  ['Qui choisit les accès Raw Silver Gold ?', 'Can consumers access Raw and Silver?'],
  ['Télécharger pour entrainer un modele', 'Can I download data for analysis or model training?'],
 ]) assert.equal(searchFaq(query,entries)[0]?.entry.question,expected,query);
});
