'use strict';
/** Build the assistant's public knowledge directly from the current FAQ page. */
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const topics = JSON.parse(fs.readFileSync(path.join(__dirname, 'faq-topics.json'), 'utf8'));
const decode = value => value.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&nbsp;/g, ' ').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(Number(n)));
const text = html => decode(html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim());
const entries = [];
let faq = fs.readFileSync(path.join(root, 'faq.html'), 'utf8');
faq = faq.replace(/<details([^>]*)>\s*<summary>([\s\S]*?)<\/summary>([\s\S]*?)<\/details>/g, (whole, attributes, summary, body) => {
  const question = text(summary);
  const id = 'faq-' + question.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-$/,'');
  const answer = [...body.matchAll(/<p[^>]*>([\s\S]*?)<\/p>/g)].map(m => text(m[1])).join('\n\n');
  if (!answer) throw new Error('Missing FAQ answer: ' + question);
  const currentId = attributes.match(/\bid="([^"]+)"/)?.[1] || id;
  entries.push({ id: currentId, question, answer, source: 'faq.html#' + currentId, tags: topics[question] || [] });
  return '<details' + (attributes.includes('id=') ? attributes : attributes + ' id="' + id + '"') + '><summary>' + summary + '</summary>' + body + '</details>';
});
if (entries.length !== Object.keys(topics).length || entries.some(entry => !topics[entry.question])) throw new Error('Review search topics after changing FAQ questions.');
const faqJsonLd = {
  '@context': 'https://schema.org',
  '@type': 'FAQPage',
  mainEntity: entries.map(entry => ({
    '@type': 'Question',
    name: entry.question,
    acceptedAnswer: { '@type': 'Answer', text: entry.answer },
  })),
};
const startMarker = '<!-- FAQ_JSONLD_START -->';
const endMarker = '<!-- FAQ_JSONLD_END -->';
const start = faq.indexOf(startMarker);
const end = faq.indexOf(endMarker, start);
if (start === -1 || end === -1) throw new Error('Missing FAQ JSON-LD markers in faq.html.');
const jsonLdBlock = startMarker + '\n  <script type="application/ld+json">\n' + JSON.stringify(faqJsonLd, null, 2).replace(/</g, '\\u003c') + '\n  </script>\n  ' + endMarker;
faq = faq.slice(0, start) + jsonLdBlock + faq.slice(end + endMarker.length);
fs.writeFileSync(path.join(root, 'faq.html'), faq);
fs.writeFileSync(path.join(root, 'faq-index.json'), JSON.stringify({ language: 'en', entries }, null, 2) + '\n');
console.log('Indexed ' + entries.length + ' FAQ answers with direct source anchors.');
