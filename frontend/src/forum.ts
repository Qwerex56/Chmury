/** Drobiazgi forum: awatary i podpisy z nazwy użytkownika, BBCode ([quote], [b], [i]) bez HTML-a od użytkowników. */

function hash(text: string) {
  let h = 2166136261
  for (const ch of text) h = Math.imul(h ^ ch.codePointAt(0)!, 16777619)
  return h >>> 0
}

const CAPS = ['#8d5524', '#b5651d', '#c0392b', '#6d4c41', '#a1887f', '#d4a03a', '#7b5e3b', '#9e2a2b']
const BACKS = ['#e8efd5', '#efe6d2', '#dfe9e2', '#f1e3d9', '#e6e1f0']

/** Mały grzybek SVG w kolorach wynikających z nazwy: każdy użytkownik ma "swój" awatar. */
export function avatarUrl(name: string) {
  const h = hash(name)
  const cap = CAPS[h % CAPS.length]
  const back = BACKS[(h >>> 3) % BACKS.length]
  const dots = (h >>> 6) % 2 === 0 ? '#f6ecd8' : 'none'
  const svg =
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="${back}"/>` +
    `<path d="M8 34C8 20 19 10 32 10s24 10 24 24c0 3-2 4-5 4H13c-3 0-5-1-5-4z" fill="${cap}"/>` +
    `<circle cx="23" cy="23" r="4" fill="${dots}"/><circle cx="40" cy="19" r="3" fill="${dots}"/>` +
    `<path d="M25 38h14l-2 18c0 2-2 3-5 3s-5-1-5-3z" fill="#f3e5d0"/></svg>`
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
}

const SIGNATURES = [
  'Darz grzyb!',
  'Kto rano wstaje, ten prawdziwki zbiera.',
  'Nie ma złych grzybów, są tylko źle przyrządzone.',
  'Wszystkie grzyby są jadalne. Niektóre tylko raz.',
  'Las to moje drugie biuro.',
  'Kosz wiklinowy > reklamówka',
  'Najlepsze miejsca zabiorę do grobu.',
  'Sezon trwa cały rok, tylko grzyby o tym nie wiedzą.',
]
export const signatureFor = (name: string) => SIGNATURES[hash(name) % SIGNATURES.length]


const escapeHtml = (text: string) =>
  text.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]!)

/** BBCode → HTML. Najpierw ucieczka całego tekstu, potem tylko nasze znaczniki, więc wstrzyknięcie HTML-a jest niemożliwe. */
export function renderPost(content: string) {
  let html = escapeHtml(content)
  for (let i = 0; i < 5; i++) {
    const next = html.replace(
      /\[quote(?:=([^\]]{1,40}))?\]([\s\S]*?)\[\/quote\]/,
      (_, author: string | undefined, body: string) =>
        `<div class="quote"><div class="quote-head">${author ? `${author} napisał(a):` : 'Cytat:'}</div>${body.trim()}</div>`,
    )
    if (next === html) break
    html = next
  }
  return html
    .replace(/\[b\]([\s\S]*?)\[\/b\]/g, '<b>$1</b>')
    .replace(/\[i\]([\s\S]*?)\[\/i\]/g, '<i>$1</i>')
    .replace(/\n/g, '<br>')
}

/** Tekst do cytowania: bez zagnieżdżonych cytatów, żeby nie rosły w nieskończoność. */
export function quoteOf(author: string, content: string) {
  const own = content.replace(/\[quote(?:=[^\]]*)?\][\s\S]*?\[\/quote\]/g, '').trim()
  return `[quote=${author.replace(/[[\]]/g, '')}]${own}[/quote]\n`
}

export const forumDate = (iso: string) =>
  new Date(iso).toLocaleString('pl-PL', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })
