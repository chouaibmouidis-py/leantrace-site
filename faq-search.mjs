/** Normalize English, French and Arabic wording for literal FAQ retrieval. */
export function normalize(value) {
  return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/[\u0622\u0623\u0625]/g, '\u0627').replace(/\u0629/g, '\u0647').replace(/\u0649/g, '\u064a')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
}

// Arabic question words and particles that carry no topic.
const arabicStopWords = ['ما', 'ماذا', 'هي', 'هو', 'هل', 'كيف', 'اين', 'متي', 'لماذا', 'من', 'الي', 'في', 'علي',
  'عن', 'مع', 'او', 'ان', 'يمكن', 'يمكنني', 'يمكننا', 'يتم', 'الذي', 'التي', 'هذا', 'هذه', 'لدي', 'لدينا', 'كل'];

/** Strip common Arabic prefixes (و، ب، ل، ال) so "والبيانات" matches "بيانات". */
function arabicStem(word) {
  if (!/^[\u0600-\u06ff]+$/.test(word)) return word;
  let w = word;
  if (w.length > 3 && /^[وفبلك]/.test(w) && w.slice(1).startsWith('ال')) w = w.slice(1);
  if (w.length > 4 && w.startsWith('ال')) w = w.slice(2);
  else if (w.length > 4 && w.startsWith('لل')) w = w.slice(2);
  else if (w.length > 3 && /^[وب]/.test(w)) w = w.slice(1);
  return w;
}

const stopWords = new Set(('a an and are as at be by can could de des do does du en est et for from how i il in is je la le les ma me mes mon my ne of on or ou our par pas peut pour que quel quelle quelles quels qui quoi se ses si sur the their this to un une vos votre we what when which who why with you your leantrace please merci bonjour').split(' '));

const arabicStopSet = new Set(arabicStopWords.map(word => normalize(word)));

/** Keep meaningful words and normalize ordinary English/French plurals. */
function tokens(value) {
  return [...new Set(normalize(value).split(' ').filter(word => word.length > 1 && !stopWords.has(word))
    .map(word => word.length > 4 && word.endsWith('s') ? word.slice(0, -1) : word)
    .map(arabicStem).filter(word => word.length > 1 && !arabicStopSet.has(word)))];
}

/** Rank existing FAQ entries without generating or modifying their answers. */
export function searchFaq(question, entries) {
  if (typeof question !== 'string' || !question.trim() || question.length > 300) return [];
  const exact = entries.find(entry => normalize(entry.question) === normalize(question));
  if (exact) return [{ entry: exact, score: 100 }];
  const words = tokens(question);
  if (!words.length) return [];
  const documents = entries.map(entry => ({ entry, title: tokens(entry.question), tags: tokens((entry.tags || []).join(' ')) }));
  return documents.map(({ entry, title, tags }) => {
    let score = 0;
    for (const word of words) {
      const matches = documents.filter(doc => doc.title.includes(word) || doc.tags.includes(word)).length;
      const weight = 1 + Math.log(1 + documents.length / (1 + matches));
      if (tags.includes(word)) score += 5 * weight;
      else if (title.includes(word)) score += 3 * weight;
    }
    return { entry, score };
  }).filter(result => result.score >= 6).sort((a, b) => b.score - a.score).slice(0, 3);
}
