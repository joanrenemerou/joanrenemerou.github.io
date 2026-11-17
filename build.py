"""Builds the website in English, Catalan, Spanish and French from src/.

    python3 build.py

English pages go to the repository root, the other languages to ca/, es/ and fr/; commit them
together with src/. Where things live:
  src/layout.html       head, masthead and footer shared by every page
  src/pages/*.html      one template per page: {{key}} inserts text from src/lang/<lang>.toml,
                        {{hook args}} inserts a list rendered from src/data.toml (see HOOKS)
  src/lang/<lang>.toml  all prose and labels of one language
  src/data.toml         news, publications, talks and CV entries, entered once for all languages
  src/collab.html       the LVK collaboration-paper list (same in every language)
Missing translations fall back to English and are listed when the build finishes.
"""
import html, json, re, tomllib
from datetime import date
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).parent
SRC, SITE, LANGS = ROOT / 'src', 'https://joanrenemerou.github.io/', ['en', 'ca', 'es', 'fr']
DATA = tomllib.loads((SRC / 'data.toml').read_text('utf-8'))
TEXT = {L: tomllib.loads((SRC / 'lang' / f'{L}.toml').read_text('utf-8')) for L in LANGS}
LAYOUT = (SRC / 'layout.html').read_text('utf-8')
missing = set()

def lookup(tree, key):
    for k in key.split('.'): tree = tree[k]
    return tree

def text(key, L):
    try: return lookup(TEXT[L], key)
    except KeyError: missing.add(f'{L} text: {key}'); return lookup(TEXT['en'], key)

def tr(v, L):
    """The language-L version of a translatable value {en, ca, es, fr}; other values are shared."""
    if not (isinstance(v, dict) and 'en' in v): return v
    if L not in v: missing.add(f'{L} data: {str(v["en"])[:60]}')
    return v.get(L, v['en'])

def when(v, L):
    """Translates the month names and words of an English date such as 'Sep 2023 – present'."""
    return re.sub(r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|present|since)\b',
                  lambda m: TEXT[L]['ui'].get('words', {}).get(m[1], m[1]), tr(v, L) or '')

def dcc(n): return f'<a href="https://dcc.ligo.org/LIGO-{n}">LIGO-{n}</a>'
def me(s): return s and s.replace('J.R. Mérou', '<span class="me">J.R. Mérou</span>')
def dated(it, L): return (w := when(it.get('when'), L)) and f'<span class="when">{w}</span>'
def title(it, L): return f'<a href="{it["url"]}">{tr(it["title"], L)}</a>' if 'url' in it else tr(it['title'], L)

# Lists rendered from data.toml. An item with a "where" or "bullets" field becomes a CV-style
# block; consecutive items with only a title and date become one dated list.
def entry(it, L):
    where = ' · '.join(x for x in (tr(it.get('where'), L), 'dcc' in it and dcc(it['dcc'])) if x)
    return ('<div class="entry">\n'
            f'  <div class="row"><span>{title(it, L)}</span>{dated(it, L)}</div>\n'
            + (where and f'  <div class="where">{where}</div>\n')
            + ('bullets' in it and '  <ul>\n' + ''.join(f'    <li>{b}</li>\n' for b in tr(it['bullets'], L))
               + '  </ul>\n' or '') + '</div>')

def entries(arg, L):
    key, *n = arg.split()
    blocks = []
    for full, group in groupby(lookup(DATA, key)[:int(n[0]) if n else None], lambda it: 'where' in it or 'bullets' in it):
        blocks += [entry(it, L) for it in group] if full else ['<ul class="dated">\n' + ''.join(
            f'  <li><span>{title(it, L)}</span>{dated(it, L)}</li>\n' for it in group) + '</ul>']
    return '\n'.join(blocks)

def contribution(c, L):
    u, names = TEXT[L]['ui'], c.get('with', [])
    who = (u['with'] + ' ' + (names[0] if len(names) == 1 else ', '.join(names[:-1]) + f' {u["and"]} ' + names[-1])
           if names else f'{c["by"]} <i>et al.</i>' if 'by' in c else u['for_lvk'] if c.get('lvk') else '')
    return (f'{u["kinds"][c["kind"]]}{u["colon"]}<i>{c["title"]}</i>' + (who and f', {who}')
            + ('dcc' in c and f' · {dcc(c["dcc"])}' or ''))

def conferences(arg, L):
    return '\n'.join(f'<h3>{year}</h3>\n' + '\n'.join(
        entry({**e, 'bullets': [contribution(c, L) for c in e['items']]}, L) for e in events)
        for year, events in groupby(DATA['talks']['conference'], lambda e: e['when'][-4:]))

def links(p, L):
    names = TEXT[L]['ui'].get('links', {})
    return ' · '.join(f'<a href="{u}">{names.get(k, k)}</a>' for k, u in p.get('links', {}).items())

def pubs(group, L):
    items = []
    for p in DATA['pubs'][group]:
        ls = links(p, L)
        venue = ' · '.join(x for x in (tr(p.get('venue'), L), ls and f'<span class="x">{ls}</span>') if x)
        rows = [f'<cite>{p["title"]}</cite>'] + [f'<{t}>{x}</{t}>' for t, x in (
            ('span', me(tr(p.get('authors'), L))), ('span', venue), ('small', tr(p.get('note'), L))) if x]
        items.append('  <li>' + '\n    '.join(rows) + '</li>')
    return '<ol class="pubs">\n' + '\n'.join(items) + '\n</ol>'

def cites(ids, L):
    byid = {p['id']: p for group in DATA['pubs'].values() for p in group if 'id' in p}
    return '<ul>\n' + ''.join(f'  <li>{me(tr(p.get("short", p.get("authors")), L))}, <i>{p["title"]}</i>, '
                              f'{tr(p["venue"], L)} · <span class="x">{links(p, L)}</span></li>\n'
                              for p in map(byid.get, ids.split())) + '</ul>'

def news(arg, L):
    return '<dl class="news">\n' + ''.join(f'  <dt>{when(n["when"], L)}</dt>\n  <dd>{tr(n["text"], L)}</dd>\n'
                                         for n in DATA['news']) + '</dl>'

def bullets(key, L):
    return '<ul>\n' + ''.join(f'  <li>{it.get("title", "")}{tr(it.get("text", ""), L)}'
                              + ('dcc' in it and ' · ' + ', '.join(map(dcc, it['dcc'])) or '') + '</li>\n'
                              for it in lookup(DATA, key)) + '</ul>'

HOOKS = dict(news=news, pubs=pubs, cites=cites, entries=entries, conferences=conferences, list=bullets,
             include=lambda f, L: (SRC / f).read_text('utf-8').rstrip(),
             count=lambda f, L: str((SRC / f).read_text('utf-8').count('<li>')))

def expand(s, L, root):
    """Fills {{root}}, {{hook args}} and {{text.key}} placeholders; text values are expanded too."""
    def sub(m):
        if m[1] == 'root': return root
        return HOOKS[m[1]](m[2], L) if m[1] in HOOKS else expand(text(m[1], L), L, root)
    return re.sub(r'\{\{\s*([\w.]+)\s*(.*?)\s*\}\}', sub, s)

def url(page, L): return SITE + ('' if L == 'en' else L + '/') + ('' if page == 'index' else page + '.html')

def build(page, L):
    ui, root, today = TEXT[L]['ui'], '' if L == 'en' else '../', date.today()
    current = lambda c: ' aria-current="page"' if c else ''
    other = lambda T: root + ('' if T == 'en' else T + '/') + page + '.html'
    page_html = LAYOUT.format(
        lang=L, root=root, url=url(page, L), year=today.year, langs_label=ui['langs'],
        title='Joan-René Mérou' if page == 'index' else f'{ui["nav"][page]} · Joan-René Mérou',
        description=html.escape(text(f'{page}.description', L)),
        alternates='\n'.join(f'<link rel="alternate" hreflang="{T}" href="{url(page, T)}">' for T in LANGS)
                   + f'\n<link rel="alternate" hreflang="x-default" href="{url(page, "en")}">',
        head=page == 'index' and '\n<script type="application/ld+json">\n'
             + json.dumps(DATA['person'], ensure_ascii=False, indent=1) + '\n</script>' or '',
        langs=' '.join(f'<a href="{other(T)}" hreflang="{T}" lang="{T}" title="{TEXT[T]["ui"]["name"]}"'
                       f'{current(T == L)}>{T.upper()}</a>' for T in LANGS),
        nav='\n    '.join(f'<a href="{p}.html"{current(p == page)}>{label}</a>' for p, label in ui['nav'].items()),
        main=expand((SRC / 'pages' / f'{page}.html').read_text('utf-8'), L, root).strip(),
        updated=ui['updated'].format(month=ui['months'][today.month - 1], year=today.year))
    out = ROOT / ('' if L == 'en' else L) / f'{page}.html'
    out.parent.mkdir(exist_ok=True)
    out.write_text(page_html, 'utf-8')

for L in LANGS:
    for page in TEXT['en']['ui']['nav']: build(page, L)
print(f'Built {len(TEXT["en"]["ui"]["nav"])} pages in {len(LANGS)} languages.')
for m in sorted(missing): print('  missing, English used:', m)
