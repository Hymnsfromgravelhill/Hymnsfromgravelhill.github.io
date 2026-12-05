export const $ = (sel, el=document)=> el.querySelector(sel);
export const html = (strings, ...values) => strings.map((s,i)=> s + (values[i] ?? "") ).join("");
export const escapeHTML = (s='') => s.toString()
  .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
  .replace(/"/g,'&quot;').replace(/'/g,'&#039;');

// Accents are dropped so "jesus" finds "Jesús". The Spanish linking mark (a͜hacer) counts as a space.
// Letters of other scripts (e.g. Tamil) and their vowel signs are kept.
export const normalize = (s='') => s.toString()
  .replace(/\u035C/g,' ')
  .normalize('NFD').replace(/[\u0300-\u036f]/g,'')
  .toLowerCase();

// Decode common HTML entities used in hymnal TXT files.
let _decoder = null;
export const decodeEntities = (s='') => {
  if (!_decoder) _decoder = document.createElement('textarea');
  _decoder.innerHTML = s;
  return _decoder.value;
};
