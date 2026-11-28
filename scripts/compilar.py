"""Gera texto compilado (padrão Planalto) a partir do texto consolidado do RHNET/SEAD.

Uso: python scripts/compilar.py <norma>   (ex.: ld122-2019, ld123-2019)
Lê  fontes/rhnet/<norma>.txt  e grava  textos/compilados/<norma>.html
Ajustes específicos de cada norma (erros do RHNET, alterações ainda não registradas lá)
ficam em AJUSTES, no fim deste arquivo.
"""
import re, html, sys, json, os, unicodedata, difflib

e = html.escape
TIPOS = {'Lei Complementar': 'LC', 'Lei Delegada': 'LD', 'Lei': 'L', 'Decreto': 'D', 'Emenda Constitucional': 'EC'}
NOTA = re.compile(r'(alterad[oa]|acrescid[oa]|revogad[oa]|inclu[íi]d[oa]|renumerad[oa]|suprimid[oa]|restabelecid[oa])\b.*?'
                  r'(Lei Complementar|Lei Delegada|Lei|Decreto|Emenda Constitucional) nº ([\d.]+)/(\d{4})', re.I)
ROT = {'alte': 'Redação dada', 'acre': 'Incluído', 'incl': 'Incluído', 'revo': 'Revogado', 'renu': 'Renumerado', 'supr': 'Suprimido', 'rest': 'Restabelecido'}


def indice():
    """número/ano/tipo -> id da norma no site"""
    ix = {}
    for arq in ['dados/sapl.json', 'dados/legisla.json', 'dados/doe.json']:
        if not os.path.exists(arq):
            continue
        d = json.load(open(arq, encoding='utf-8'))
        d = d['itens'] if isinstance(d, dict) else d
        for x in d:
            if x.get('n') and x.get('d'):
                ix.setdefault((x['tp'], str(x['n']).replace('.', ''), x['d'][:4]), x['id'])
    return ix


IX = indice()
EXT = json.load(open('dados/atos_externos.json', encoding='utf-8')) if os.path.exists('dados/atos_externos.json') else {}
SIG = {'Decreto': 'DEC', 'Lei': 'LEI', 'Lei Complementar': 'LCP', 'L': 'LEI', 'D': 'DEC', 'LC': 'LCP'}


def externo(tipo, n, a):
    v = EXT.get(f"{SIG.get(tipo, tipo)}-{n.replace('.', '')}-{a}") or {}
    return f"https://diario.imprensaoficial.am.gov.br/ver-pdf/{v['ed'][0]}" if v.get('ed') else None


def nota(s):
    m = NOTA.search(s)
    if not m:
        return None
    k = m.group(1).lower()[:4].replace('í', 'i')
    tipo_nota = 'revo' if k == 'supr' else ('alte' if k == 'rest' else k)
    tipo, n, a = m.group(2), m.group(3), m.group(4)
    tipo = {k.lower(): k for k in TIPOS}[tipo.lower()]
    return {'tipo': tipo_nota, 'txt': f'({ROT[k]} pel{"o" if tipo == "Decreto" else "a"} {tipo} nº {n}, de {a})',
            'id': IX.get((TIPOS[tipo], n.replace('.', ''), a)), 'url': externo(tipo, n, a)}


def mk(tipo, txt, n, a, t='L'):
    return {'tipo': tipo, 'txt': txt, 'id': IX.get((t, n.replace('.', ''), a)), 'url': externo(t, n, a)}


def anota(s):
    n = nota(s)
    if n:
        n['txt'] = n['txt'].replace('(Redação dada', '(Alterada').replace('(Incluído', '(Incluída').replace('(Revogado', '(Revogada')
    return n


def lk(no):
    if not no:
        return ''
    if no.get('id'):
        return f'<a class="nt" href="#{no["id"]}">{e(no["txt"])}</a>'
    if no.get('url'):
        return f'<a class="nt" href="{no["url"]}" target="_blank" rel="noopener" title="Edição do DOE em que o ato foi publicado">{e(no["txt"])}</a>'
    return f'<span class="nt">{e(no["txt"])}</span>'


# ---------------- leitura ----------------
def ler(arq):
    L = open(arq, encoding='utf-8').read().split('\n')
    fim = next(k for k, l in enumerate(L) if l.strip() == 'Publicação:')
    L = L[2:fim]
    ia = next((k for k, l in enumerate(L) if l.strip() == 'ANEXO ÚNICO'), len(L))
    return [l.strip() for l in L[:ia]], L[ia:]


REF = re.compile(r'^((Lei Delegada|Decreto|Resolução|Resolução CPE|Portaria|Portaria Conjunta|Portaria GPGE|Instrução Normativa|Parecer|Ementa Parecer)\b[^-–]{0,70}'
                 r'|(Arts?\.|Artigo|§|Parágrafo único|Inciso [IVXL]+)\s[^-–]{0,40}\bd[aoe]s?\s(Decreto|Lei|Lei Delegada|Resolução|Portaria|Constituição)\b[^-–]{0,40})$')
INLINE = re.compile(r'\s*\(([^()]*\b(?:suprimid|revogad|alterad|acrescid|restabelecid)[^()]*(?:Lei|Decreto)[^()]*)\)\s*$', re.I)


def limpar(L):
    out = []
    for l in L:
        if re.match(r'^(Resolução|Parecer|Ementa Parecer|Portaria|Instrução Normativa)( CPE| GPGE)? nº [\d./]+(-?[A-Z/]+)?(\s*-\s*[A-Z/]+)?$', l):
            continue
        if re.match(r'^\(\d{1,2}\) (Redação conferida|Dispositivos? |Artigo |Parágrafo |Revogad|Tem-se|Têm-se)', l):
            continue
        if l in ('Atos Relacionados', 'Ato Relacionado') or l.startswith('Correto:') or (REF.match(l) and not re.search(r'(alterad|acrescid|revogad|suprimid|restabelecid|inclu[íi]d)', l)) or re.match(r'^"[^"]*\(sic\)[^"]*"$', l):
            continue
        l = re.sub(r'\s*\("[^"]*\(sic\)[^"]*"\)', '', l)
        l = re.sub(r'\s\(\d{1,2}\)(?=[\s.;:,]|$)', '', l)
        l = re.sub(r'^(.*\S)\s*\(\d{1,2}\)$', r'\1', l)
        out.append(l)
    return out


def chave(t):
    t = re.sub(r'\((Redação dada|Incluíd[oa]|Revogad[oa]|Renumerad[oa]|Alterad[oa]|Suprimid[oa])[^)]*\)', '', t)
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'\s+', ' ', re.sub(r'[^\w ]', ' ', t)).strip()


REFIX = {}
VERBO = re.compile(r'\b(alterad|acrescid|revogad|suprimid|restabelecid|inclu[íi]d|renumerad)[oa]s?\b.{0,60}\bpel[oa]s?\b')


def vigente(l, ref):
    """a linha está (ou quase está) no texto vigente de referência?"""
    k = chave(l)
    if k in ref:
        return True
    pre = ' '.join(k.split()[:4])
    cand = REFIX.get(pre, [])
    return any(difflib.SequenceMatcher(None, k, c).ratio() > 0.9 for c in cand)


def bloco_ref(L, i, ref, it):
    """Lê o bloco de histórico do RHNET depois de uma Nota Remissiva:
    [Alterações Anteriores: nota, texto(s) ...] [Redação Original: texto(s)].
    Linhas de texto que já estão no texto vigente de referência encerram o bloco."""
    hist, origs, modo, nt = [], [], None, None
    while i < len(L):
        l = L[i]
        if not l:
            i += 1; continue
        if l.startswith('Altera'):
            modo = 'ant'; i += 1; continue
        if l == 'Redação Original':
            modo = 'orig'; i += 1; continue
        if modo is None or l == 'Nota Remissiva':
            break
        if VERBO.search(l) and nota(l):
            nt = nota(l); i += 1; continue
        if vigente(l, ref) and not (modo == 'ant' and nt and (not hist or hist[-1][0] is not nt)):
            break
        j = i + 1
        while j < len(L) and not L[j]:
            j += 1
        if j < len(L) and L[j] == 'Nota Remissiva' and (origs or hist):
            break  # linha seguida de nota própria: é dispositivo vigente
        (origs if modo == 'orig' else hist).append((nt, l)); i += 1
    grupos = []
    for nt_, t_ in hist:
        if not grupos or grupos[-1][0] is not nt_:
            grupos.append((nt_, []))
        grupos[-1][1].append(t_)
    it['ant'] = [(g[0], t_) for g in grupos[::-1] for t_ in g[1]]
    it['orig'] = origs[0][1] if origs else None
    it['extra'] = [t for _, t in origs[1:]]
    return i


def corpo(L, ref=None):
    L = limpar(L)
    itens, i = [], 0
    while i < len(L):
        l = L[i]
        if l == 'Nota Remissiva' and itens and ref:
            it = itens[-1]
            j = i + 1
            while j < len(L) and not L[j]:
                j += 1
            if L[j].startswith('Altera') or L[j] == 'Redação Original':
                k2 = next((q for q in range(j, min(j + 6, len(L))) if VERBO.search(L[q]) and nota(L[q])), None)
                it['nota'] = nota(L[k2]) if k2 is not None else {'tipo': 'alte', 'txt': '', 'id': None}
                i = bloco_ref(L, j, ref, it)
            else:
                it['nota'] = nota(L[j]) or {'tipo': 'alte', 'txt': '(' + L[j] + ')', 'id': None}
                i = bloco_ref(L, j + 1, ref, it)
            continue
        if l == 'Nota Remissiva' and itens:
            it = itens[-1]
            it['nota'] = nota(L[i + 1]) or {'tipo': 'alte', 'txt': '(' + L[i + 1] + ')', 'id': None}
            i += 2
            while i < len(L) and not L[i]:
                i += 1
            ant = []
            if i < len(L) and L[i].startswith('Altera'):
                i += 1
                while i + 1 < len(L):
                    while i < len(L) and not L[i]:
                        i += 1
                    if i + 1 < len(L) and NOTA.search(L[i]) and re.search(r'\b(alterad|acrescid|revogad|suprimid|restabelecid|inclu[íi]d)[oa]s?\b.{0,40}\bpel[oa]s?\b', L[i]):
                        j = i + 1
                        while j < len(L) and not L[j]:
                            j += 1
                        ant.append((nota(L[i]), L[j]))
                        i = j + 1
                    else:
                        break
            orig = None
            while i < len(L) and not L[i]:
                i += 1
            if i < len(L) and L[i] == 'Redação Original':
                j = i + 1
                while j < len(L) and not L[j]:
                    j += 1
                orig = L[j]
                i = j + 1
            it['ant'] = ant[::-1]
            it['orig'] = orig
            continue
        if ref and (l == 'Redação Original' or l.startswith('Altera')):
            i += 1; continue
        if ref and re.match(r'^("?Caput"?|Inciso|Alínea|Art\.|Arts\.|§|Parágrafo|Seção|Subseção|Capítulo|Título|Item)\b', l) and l.endswith('.') \
                and re.search(r'\b(alterad|acrescid|revogad|suprimid|restabelecid|inclu[íi]d|renumerad)[oa]s?\b.{0,60}\bpel[oa]s?\b', l) and chave(l) not in ref:
            if itens and not itens[-1].get('nota') and nota(l):
                itens[-1].update(nota=nota(l), ant=[], orig=None)
            i += 1; continue
        if l:
            m = INLINE.search(l)
            if m and nota(m.group(1)):
                itens.append({'t': l[:m.start()].strip(), 'nota': nota(m.group(1)), 'ant': [], 'orig': None})
            else:
                itens.append({'t': l})
        i += 1
    return itens


def cls(t):
    if re.match(r'^LEI DELEGADA N', t):
        return 'tit'
    if re.match(r'^(DISPÕE|ESTABELECE)', t):
        return 'ementa'
    if re.match(r'^Art\. ?\d', t):
        return 'art'
    if re.match(r'^(CAP[IÍ]TULO|Seç[aã]o|Subseç[aã]o)\b', t) or (t.replace('º', '').isupper() and len(t) < 260 and not t.startswith('LEI DELEGADA:')):
        return 'tit'
    return 'p'


def ancora(t):
    m = re.match(r'^Art\. ?(\d+)(?:\.?º)?(-[A-Z])?', t)
    return f' id="art{m.group(1)}{(m.group(2) or "").lower().replace("-", "")}"' if m else ''


def mesmo(a, b):
    return re.sub(r'\W', '', a).lower() == re.sub(r'\W', '', b).lower()


def html_corpo(itens, ref_mode=False):
    H = []
    for x in itens:
        t = x['t']; c = cls(t); no = x.get('nota')
        if not no:
            H.append(f'<p class="{c}"{ancora(t)}>{e(t)}</p>'); continue
        if x.get('orig') and not (no['tipo'] == 'alte' and not x.get('ant') and mesmo(x['orig'], t)):
            H.append(f'<p class="{c} old"><strike>{e(x["orig"])}</strike></p>')
            for t3 in x.get('extra', []):
                H.append(f'<p class="{cls(t3)} old"><strike>{e(t3)}</strike></p>')
        if no['tipo'] == 'revo' and not x.get('orig') and x.get('ant'):
            n2, t2 = x['ant'][-1]
            H.append(f'<p class="{c}"><strike>{e(t2)}</strike> {lk(n2)} {lk(no)}</p>'); continue
        ant = x.get('ant', [])
        for q, (n2, t2) in enumerate(ant):
            ult = q + 1 == len(ant) or ant[q + 1][0] is not n2
            H.append(f'<p class="{cls(t2) if ref_mode else c} old"><strike>{e(t2)}</strike> {lk(n2) if ult else ""}</p>')
        if no['tipo'] == 'revo':
            base = x.get('orig') or t
            if H and H[-1] == f'<p class="{c} old"><strike>{e(base)}</strike></p>':
                H.pop()
            H.append(f'<p class="{c}"{ancora(base)}><strike>{e(base)}</strike> {lk(no)}</p>')
        else:
            H.append(f'<p class="{c}"{ancora(t)}>{e(t)} {lk(no)}</p>')
    return H


# ---------------- anexo (tabelas) ----------------
CAB = re.compile(r'^(QUANTIDADE|QTDE?\.?|CARGOS?(/FUNÇ(ÃO|ÕES))?|FUNÇ(ÃO|ÕES)|SIMBOLOGIA|\(%\)|%|VALOR.*|\(R\$\)|DENOMINAÇÃO|NÍVEL|NOMENCLATURA.*|SIMBOLOGIA .*)$', re.I)


CODIGO = re.compile(r'^([A-Z]{1,5}[\s–-]*\d{0,3}[A-Z]?|[-—–]|[\d.,%R$ ]+|)$')


def anexo(A, extra_notas):
    toks = []
    i = 0
    while i < len(A):
        l = A[i]
        s = l.strip(' \xa0')
        if l.strip() == 'Nota Remissiva':
            notas = []
            i += 1
            while i < len(A) and (not A[i].strip() or NOTA.search(A[i]) or A[i].strip().startswith('Altera') or ' pel' in A[i]):
                if NOTA.search(A[i]) or ' pel' in A[i]:
                    notas.append(anota(A[i]) or {'tipo': 'alte', 'txt': '(' + A[i].strip() + ')', 'id': None})
                i += 1
            toks.append(('NOTA', notas)); continue
        if l.replace('\t', '').strip(' \xa0') == '' and '\t' in l and '\xa0' in l:
            toks.append(('C', ''))
        elif s and s != '\t' and s.strip():
            toks.append(('C', s.strip()))
        i += 1
    H = ['<div class="anexo">']
    cols = 0; row = []; parte = None

    def fecha():
        nonlocal cols, row
        if row:
            H.append('<tr>' + ''.join(f'<td>{e(c)}</td>' for c in row) + '</tr>')
            row = []
        if cols:
            H.append('</tbody></table>')
        cols = 0

    k = 0
    while k < len(toks):
        tp, v = toks[k]
        if tp == 'NOTA':
            if row:
                H.append('<tr>' + ''.join(f'<td>{e(c)}</td>' for c in row) + '</tr>'); row = []
            H.append('<p class="notas">' + ' '.join(lk(n) for n in v) + '</p>'); k += 1; continue
        if CAB.match(v):
            fecha()
            cab = []
            while k < len(toks) and toks[k][0] == 'C' and CAB.match(toks[k][1]):
                cab.append(toks[k][1]); k += 1
            cols = len(cab)
            H.append('<table class="tab"><thead><tr>' + ''.join(f'<th>{e(c)}</th>' for c in cab) + '</tr></thead><tbody>')
            continue
        if cols:
            if not row and not re.match(r'^\d{1,4}$', v) and v not in ('', '-', '—'):
                fecha()  # fim da tabela: título seguinte
            else:
                if len(row) == 2 and cols == 3 and re.match(r'^\d{1,4}$', v):
                    row.append('')  # simbologia vazia; v inicia a próxima linha
                    H.append('<tr>' + ''.join(f'<td>{e(c)}</td>' for c in row) + '</tr>'); row = []
                    continue
                if len(row) == 2 and not CODIGO.match(v) and not re.match(r'^\d{1,4}$', v):
                    row[1] += ' ' + v; k += 1; continue  # cargo quebrado em duas linhas
                row.append(v); k += 1
                if len(row) == cols:
                    H.append('<tr>' + ''.join(f'<td>{e(c)}</td>' for c in row) + '</tr>'); row = []
                continue
        if (re.match(r'^\d{1,4}$', v) and k + 2 < len(toks) and toks[k + 1][0] == 'C' and toks[k + 2][0] == 'C'
                and CODIGO.match(toks[k + 2][1]) and not re.match(r'^\d{1,4}$', toks[k + 1][1])):
            cols = 3  # tabela sem cabeçalho no RHNET
            H.append('<table class="tab"><thead><tr><th>QUANTIDADE</th><th>CARGO</th><th>SIMBOLOGIA</th></tr></thead><tbody>')
            continue
        m = re.match(r'^PARTE (\d+)$', v)
        if m:
            parte = m.group(1)
            H.append(f'<h4 class="parte" id="parte{parte}">PARTE {parte}</h4>')
            for n in extra_notas.get(parte, []):
                H.append(f'<p class="notas">{lk(n)} <span class="nc">— alteração ainda não refletida na tabela abaixo; consulte a lei.</span></p>')
        elif v:
            H.append(f'<p class="tit">{e(v)}</p>')
        k += 1
    fecha()
    novas = [p for p in extra_notas if p.startswith('nova:')]
    for p in novas:
        H.append(f'<h4 class="parte">PARTE {p[5:]}</h4>' + ''.join(f'<p class="notas">{lk(n)} <span class="nc">— parte incluída; a tabela está na lei indicada.</span></p>' for n in extra_notas[p]))
    H.append('</div>')
    return H


CSS = '''<style>.comp p{margin:.35em 0;text-align:justify}.comp .tit{text-align:center;font-weight:700;margin-top:1em}
.comp .ementa{margin-left:50%;font-size:.95em}.comp .art{margin-top:.8em}.comp strike,.comp .old{color:#7a7a7a}
.comp .nt{font-size:.9em;color:#0b5394}.comp .cab{background:#f3f6fa;border-left:4px solid #0b5394;padding:.6em .9em;font-size:.9em}
.comp .anexo{margin-top:2em;border-top:2px solid #0b5394;padding-top:1em}.comp h4.parte{margin:1.6em 0 .3em;color:#0b5394}
.comp table.tab{border-collapse:collapse;width:100%;margin:.4em 0 .8em;font-size:.9em}.comp .tab th,.comp .tab td{border:1px solid #c9d3df;padding:.25em .5em}
.comp .tab th{background:#eef2f7}.comp .tab td:first-child{text-align:center;width:6em}.comp .notas{font-size:.85em;margin:.2em 0}.comp .nc{color:#666}.comp .alerta{border-left-color:#c77700;background:#fff7e6}.comp .ok{border-left-color:#2e7d32;background:#eef7ee}</style>'''


CITA = {'ld122-2019': r'Lei\s*Delegada\s*n[.º°\s]*122\b', 'ld123-2019': r'Lei\s*Delegada\s*n[.º°\s]*123\b',
        'lei1639-1983': r'Lei\s*(?:Estadual\s*)?n[.º°\s]*1\.?639\b'}
# atos que só citam a norma (conferidos manualmente)
IGNORAR = {'ld122-2019': {('LD', '123', '2019')}}
VERB_ALT = re.compile(r'(passa(m)? a vigorar|alterad|revogad|acrescid|inclu[íi]d|suprimid|nova redação|ficam? (criad|transformad|extint))', re.I)


def conferir_base(norma, html_final):
    """Procura na base do site (2019 em diante) leis que alteram a norma e que não aparecem
    em nenhuma nota do texto compilado. Elas são listadas no topo para a equipe consolidar."""
    pat = CITA.get(norma)
    if not pat:
        return ''
    D = {}
    for arq in ['dados/sapl.json', 'dados/legisla.json', 'dados/doe.json']:
        if os.path.exists(arq):
            d = json.load(open(arq, encoding='utf-8'))
            for x in (d['itens'] if isinstance(d, dict) else d):
                if x.get('txt') and x['tp'] in ('L', 'LC', 'LD') and x.get('n'):
                    D.setdefault((x['tp'], str(x['n']), x['d'][:4]), x)
    txt_final = html.unescape(html_final)
    faltam = []
    for (tp, n, a), x in sorted(D.items(), key=lambda k: k[0][2]):
        if (tp, n, a) in IGNORAR.get(norma, ()) or not os.path.exists(x['txt']):
            continue
        t = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', open(x['txt'], encoding='utf-8').read())))
        if not any(VERB_ALT.search(t[max(0, m.start() - 250):m.end() + 250]) for m in re.finditer(pat, t)):
            continue
        nf = f'{int(n):,}'.replace(',', '.')
        if re.search(r'(Lei|Lei Complementar|Lei Delegada) nº ' + re.escape(nf) + r'[,/]', txt_final):
            continue
        faltam.append(x)
    if not faltam:
        return '<p class="cab ok">Conferência com a base do site: todas as leis da base (2019 em diante) que alteram esta norma estão refletidas nas notas.</p>'
    li = ''.join(f'<li><a href="#{x["id"]}">{e(x["t"])}</a></li>' for x in faltam)
    return ('<div class="cab alerta"><b>Conferência com a base do site:</b> estas leis citam alteração desta norma e ainda não '
            f'aparecem nas notas do texto compilado. Verificar e consolidar:<ul>{li}</ul></div>')


def compilar(norma):
    corpo_l, anexo_l = ler(f'fontes/rhnet/{norma}.txt')
    rf = f'fontes/referencia/{norma}.txt'
    ref = {chave(l) for l in open(rf, encoding='utf-8')} if os.path.exists(rf) else None
    REFIX.clear()
    for k in ref or []:
        REFIX.setdefault(' '.join(k.split()[:4]), []).append(k)
    itens = corpo(corpo_l, ref)
    aj = AJUSTES.get(norma)
    extra = {}
    if aj:
        extra = aj(itens) or {}
    H = html_corpo(itens, ref is not None)
    if anexo_l:
        H += anexo(anexo_l, extra)
    cab = ('<p class="cab"><b>Texto compilado</b> — redações anteriores aparecem <strike>riscadas</strike>, seguidas do ato que as alterou '
           '(com link, quando o ato está na base). Fontes: texto original (Legisla/DOE), notas remissivas do RHNET/SEAD e atos alteradores '
           'publicados no DOE/SAPL. Este texto não substitui o publicado no Diário Oficial.</p>')
    os.makedirs('textos/compilados', exist_ok=True)
    out = f'textos/compilados/{norma}.html'
    corpo_html = '\n'.join(H)
    cab += conferir_base(norma, corpo_html)
    open(out, 'w', encoding='utf-8').write(CSS + '<div class="comp">' + cab + '\n' + corpo_html + '</div>\n')
    print(norma, len(H), 'blocos')


# ---------------- ajustes por norma ----------------
def achar(itens, p, depois=0):
    return next(k for k, x in enumerate(itens) if k >= depois and x['t'].startswith(p))


def aj_ld122(itens):
    for p, o in [('b) (Revogado).', 'b) Unidade Gestora de Projetos Especiais;'), ('c) (Revogado).', 'c) Companhia de Saneamento do Amazonas - COSAMA')]:
        k = next(k for k, x in enumerate(itens) if x['t'] == p and (x.get('orig') or '').startswith('VII'))
        itens[k]['orig'] = o
    itens[achar(itens, 'VIII')]['t'] = 'VIII - Secretaria de Estado das Cidades e Territórios:'
    # erro de cadastro no RHNET: alínea "d" do art. 5º, VII, apontando a SECT (que segue ativa) como incluída e revogada
    itens[:] = [x for x in itens if not (x['t'] == 'd) (Revogado).' and any(t2.startswith('d) Secretaria de Estado das Cidades') for _, t2 in x.get('ant', [])))]
    # a SSP não foi extinta: a Lei 6.225/2023 só retirou a vinculação do DETRAN (alínea a), que passou à SEGOV (inciso XIV)
    for x in itens:
        if x['t'].startswith('VI - (Revogado)') and (x.get('orig') or '').startswith('VI - Secretaria de Estado de Segurança Pública'):
            x['t'] = x['orig']; x.pop('nota', None); x['orig'] = None
    k = achar(itens, 'q) Secretaria de Estado do Desporto')
    itens.insert(k + 1, {'t': 'r) Secretaria de Estado dos Direitos da Pessoa com Deficiência - SEPcD;', 'nota': mk('acre', '(Incluído pela Lei nº 7.404, de 2025)', '7.404', '2025')})
    x = itens[achar(itens, 'II - a Polícia Civil')]
    x.update(orig=x['t'], ant=[], t='II - a Polícia Civil, a Polícia Militar, o Corpo de Bombeiros Militar e a Defesa Civil do Amazonas, subordinados diretamente ao Governador do Estado e integrando, para efeitos operacionais, o Sistema Estadual de Segurança Pública;',
             nota=mk('alte', '(Redação dada pela Lei nº 7.056, de 2024)', '7.056', '2024'))
    x = itens[achar(itens, 'e) Companhia de Gás do Estado do Amazonas')]
    x.update(orig=x['t'], ant=[], t='e) (Revogada);', nota=mk('revo', '(Revogado pela Lei nº 6.521, de 2023)', '6.521', '2023'))
    k = achar(itens, 'a) Departamento Estadual de Trânsito - DETRAN')
    n6521 = mk('acre', '(Incluído pela Lei nº 6.521, de 2023)', '6.521', '2023')
    itens[k + 1:k + 1] = [{'t': 'XV - Secretaria de Estado de Energia, Mineração e Gás - SEMIG:', 'nota': n6521},
                          {'t': 'a) Companhia de Gás do Estado do Amazonas - CIGÁS.', 'nota': n6521}]
    x = itens[achar(itens, 'II - o Reitor da Universidade do Estado do Amazonas, o Reitor')]
    x['ant'].insert(1, (mk('alte', '(Redação dada pela Lei nº 6.780, de 2024)', '6.780', '2024'),
                        'II - o Reitor da Universidade do Estado do Amazonas, o Reitor da Fundação Universidade Aberta da Terceira Idade, o Coordenador-Geral da Unidade de Gerenciamento do Programa de Aceleração do Desenvolvimento da Educação do Amazonas, o Coordenador Executivo da Unidade Gestora de Projetos Especiais, o Delegado-Geral de Polícia e os Comandantes da Polícia Militar do Estado e do Corpo de Bombeiros Militar;'))


def aj_ld123(itens):
    n7056 = lambda t: mk(t, '(Incluído pela Lei nº 7.056, de 2024)' if t == 'acre' else '(Redação dada pela Lei nº 7.056, de 2024)', '7.056', '2024')
    # Lei 7.056/2024, art. 10, II e III
    x = itens[achar(itens, 'Parágrafo único. O Sistema de Segurança Pública do Estado do Amazonas')]
    if 'Defesa Civil' not in x['t'] and not x.get('nota'):
        x.update(orig=x['t'], ant=[], nota=n7056('alte'),
                 t='Parágrafo único. O Sistema de Segurança Pública do Estado do Amazonas é composto pelas Polícias Civil e Militar, Corpo de Bombeiros Militar e Defesa Civil do Amazonas, todos operacionalmente subordinados às diretrizes políticas da Secretaria de Estado de Segurança Pública.')
    x = itens[achar(itens, 'Art. 53.')]
    if 'Defesa Civil' not in x['t'] and not x.get('nota'):
        x.update(orig=x['t'], ant=[], nota=n7056('alte'),
                 t='Art. 53. A Polícia Civil, a Polícia Militar, o Corpo de Bombeiros Militar e a Defesa Civil do Amazonas, órgãos da Administração Direta, integrantes do Sistema de Segurança Pública do Estado do Amazonas, todos operacionalmente subordinados a diretrizes políticas da Secretaria de Estado de Segurança Pública, tem suas finalidades estabelecidas na Constituição do Estado e nas leis de organização próprias.')
    # Lei 7.056/2024, art. 10, I: Subseção IX-A? (a lei a chama "Subseção IX" da Seção IV, com o art. 56-A)
    k = achar(itens, 'Seção V', achar(itens, 'Art. 56.'))
    itens[k:k] = [{'t': 'Subseção IX', 'nota': n7056('acre')}, {'t': 'Da Defesa Civil do Amazonas', 'nota': n7056('acre')},
                  {'t': 'Art. 56-A. A Defesa Civil do Amazonas, órgão componente da Administração Direta do Poder Executivo, com autonomia administrativa, operacional, orçamentária e financeira, integrante do Sistema de Segurança Pública do Estado do Amazonas e representante do órgão central do Sistema Estadual de Proteção e Defesa Civil – SEPDC, com subordinação ao Governador do Estado e vinculação, para fins operacionais, ao Corpo de Bombeiros Militar do Estado do Amazonas, tem como finalidades:', 'nota': n7056('acre')},
                  {'t': 'I - estabelecer medidas de proteção da população, eliminando e/ou reduzindo os riscos de desastres, através das ações de prevenção, mitigação, preparação, resposta e recuperação, de forma multissetorial por meio do Sistema Estadual de Proteção e Defesa Civil;', 'nota': n7056('acre')},
                  {'t': 'II - executar a Política Estadual de Proteção e Defesa Civil - PEPDEC, no âmbito do Estado do Amazonas.', 'nota': n7056('acre')}]
    # Lei 7.404/2025, art. 8º, II
    k44 = achar(itens, 'Art. 44.')
    x = itens[achar(itens, 'V - em virtude da absorção das atividades da extinta Secretaria de Estado dos Direitos da Pessoa', k44)]
    if not x.get('nota'):
        x.update(orig=x['t'], ant=[], nota=mk('revo', '(Revogado pela Lei nº 7.404, de 2025)', '7.404', '2025'))
    n7404 = mk('acre', '(Incluído pela Lei nº 7.404, de 2025)', '7.404', '2025')
    k = achar(itens, 'Subseção XIX')
    itens[k:k] = [{'t': 'Subseção XVIII', 'nota': n7404}, {'t': 'Da Secretaria de Estado dos Direitos da Pessoa com Deficiência - SEPcD', 'nota': n7404},
                  {'t': 'Art. 48-D. A Secretaria de Estado dos Direitos da Pessoa com Deficiência - SEPcD, órgão formulador e executor de políticas públicas, tem como finalidades a articulação, a formulação, a execução e a implementação de políticas públicas voltadas para a melhoria da qualidade de vida das pessoas com deficiência e de suas famílias no Estado do Amazonas, em conformidade com as diretrizes governamentais e as deliberações dos conselhos específicos.', 'nota': n7404}]
    # alterações do Anexo Único feitas por leis que o RHNET ainda não registrou
    A = lambda n, a, txt: mk('alte', txt, n, a)
    return {
        '1': [A('5.243', '2020', '(Alterada pela Lei nº 5.243, de 2020: cargos da Casa Civil transformados para a UIAC)'), A('6.105', '2022', '(Alterada pela Lei nº 6.105, de 2022: cargo de Secretário Executivo de Projetos Especiais transferido à SEGOV)')],
        '20': [A('7.404', '2025', '(Alterada pela Lei nº 7.404, de 2025: cargos transferidos à SEPcD)'), A('7.741', '2025', '(Alterada pela Lei nº 7.741, de 2025: 7 cargos criados para o MEPCT)')],
        '23': [A('7.814', '2025', '(Alterada pela Lei nº 7.814, de 2025: 14 Assessores I e 12 Assessores II criados)')],
        '26': [A('5.733', '2021', '(Alterada pela Lei nº 5.733, de 2021: Assessor I transformado em Coordenador da CORE)')],
        '30': [A('6.780', '2024', '(Alterada pela Lei nº 6.780, de 2024)')],
        '37': [A('6.868', '2024', '(Alterada pela Lei nº 6.868, de 2024: acrescida Tabela de Funções Gratificadas)')],
        '45': [A('7.290', '2025', '(Alterada pela Lei nº 7.290, de 2025: 1 Chefe de Departamento e 1 Subgerente criados)')],
        'nova:61': [mk('acre', '(Incluída pela Lei nº 7.404, de 2025 — SEPcD)', '7.404', '2025')],
    }


def aj_lei1639(itens):
    """LC 290/2026: partes que o RHNET ainda não incorporou (conferido com o texto da LC no DOE
    e com a consolidação da PGE)."""
    n = mk('acre', '(Incluído pela Lei Complementar nº 290, de 2026)', '290', '2026', 'LC')
    novo = lambda lst: [{'t': t, 'nota': n} for t in lst]
    # art. 4.º: a LC 290/2026 (art. 3.º) deu nova redação a todos os incisos e alíneas;
    # a estrutura anterior (LC 270/2025) fica riscada, com a nota de cada ato.
    alt290 = mk('alte', '(Redação dada pela Lei Complementar nº 290, de 2026)', '290', '2026', 'LC')
    sub290 = {'tipo': 'revo', 'txt': alt290['txt'], 'id': alt290['id'], 'url': alt290.get('url')}
    k0 = achar(itens, 'Art. 4.º - A Procuradoria-Geral do Estado tem a seguinte estrutura')
    k1 = next(k for k in range(k0 + 1, len(itens)) if itens[k]['t'].startswith('§ 1'))
    if not any(x['t'] == 'VII - ÓRGÃOS DE ATRIBUIÇÃO ESPECIAL:' and x.get('nota') is alt290 for x in itens):
        velhos = []
        for x in itens[k0 + 1:k1]:
            if '290' in (x.get('nota') or {}).get('txt', ''):
                continue  # já era a redação da LC 290 no RHNET; substituída pela lista completa abaixo
            if (x.get('nota') or {}).get('tipo') == 'revo':
                velhos.append(x)
            else:
                velhos.append({'t': x['t'], 'nota': sub290, 'ant': [(x.get('nota'), x['t'])], 'orig': None})
        ART4_290 = [
        "I - ÓRGÃO DE DELIBERAÇÃO SUPERIOR:",
        "a) Conselho de Procuradores do Estado;",
        "II - ÓRGÃOS DE DIREÇÃO SUPERIOR:",
        "a) Gabinete do Procurador-Geral do Estado;",
        "b) Gabinete do Subprocurador-Geral do Estado;",
        "c) Gabinetes dos Subprocuradores-Gerais-Adjuntos do Estado;",
        "d) Gabinete do Procurador Corregedor-Geral;",
        "III - ÓRGÃOS DE ASSESSORAMENTO SUPERIOR:",
        "a) Superintendência-Geral da Procuradoria-Geral do Estado;",
        "b) Superintendência-Geral de Tecnologia da Informação;",
        "c) Assessoria Especial;",
        "d) Coordenadorias de Assuntos do Gabinete;",
        "IV - ÓRGÃOS DE ASSESSORAMENTO E ASSISTÊNCIA:",
        "a) Coordenadoria do Centro de Estudos Jurídicos - CEJUR;",
        "b) Escola Superior de Advocacia Pública - ESAP;",
        "c) Superintendência de Gestão Estratégica - SGR;",
        "1) Coordenadoria de Gestão Estratégica;",
        "d) Superintendência de Inovação e Desenvolvimento Tecnológico - SIDT;",
        "e) Unidade de Controle Interno - UCI;",
        "f) Coordenadoria de Cálculos e Perícias - CCALC;",
        "g) Coordenadoria de Pesquisa Jurídica - CPJ;",
        "h) Coordenadoria de Articulação do Sistema de Apoio Jurídico - CASAJ;",
        "i) Coordenadoria de Planejamento e Uniformização do Contencioso - CPUC;",
        "j) Coordenadoria de Precatórios - CPREC;",
        "k) Coordenadoria de Transparência e Ouvidoria - CTO;",
        "V - ÓRGÃOS DE ADMINISTRAÇÃO SISTÊMICA (ATIVIDADES - MEIO):",
        "a) Coordenadoria Administrativa e Financeira - CAF;",
        "1) Gerência de Serviços Gerais;",
        "2) Gerência de Patrimônio;",
        "3) Gerência de Material;",
        "4) Gerência Administrativa da PEDF;",
        "b) Coordenadoria de Automação Processual;",
        "1) Gerência de Protocolo e Arquivo;",
        "c) Coordenadoria Orçamentária e Financeira - COF;",
        "1) Gerência de Orçamento e Finanças;",
        "2) Gerência de Contabilidade;",
        "d) Coordenadoria de Cerimonial e Comunicação - COCECOM;",
        "1) Gerência de Comunicação Interna;",
        "e) Coordenadoria de Gestão de Pessoas;",
        "1) Gerência de Pessoal;",
        "2) Gerência de Folha de Pagamento;",
        "f) Superintendência de Tecnologia da Informação;",
        "1) Coordenadoria de Tecnologia da Informação;",
        "2) Coordenadoria de Infraestruturas e Redes;",
        "3) Coordenadoria de Suporte e Atendimento;",
        "3.1) Gerência de Informática;",
        "4) Coordenadoria de Soluções e Inovações de Sistemas de Informação;",
        "VI - ÓRGÃOS DE EXECUÇÃO (ATIVIDADES - FIM):",
        "a) Procuradoria Administrativa - PA;",
        "b) Procuradoria Judicial Comum - PJC;",
        "c) Procuradoria de Saúde - PS;",
        "d) Procuradoria do Pessoal Civil - PPC;",
        "e) Procuradoria do Pessoal Temporário - PPT;",
        "f) Procuradoria do Patrimônio Imobiliário e Fundiário - PPIF;",
        "g) Procuradoria do Meio Ambiente - PMA;",
        "h) Procuradoria do Contencioso Tributário - PROCONT;",
        "i) Procuradoria da Dívida Ativa e Cobrança Extrajudicial - PRODACE;",
        "1) Coordenadoria de Parcelamento da Dívida Ativa - CPDA;",
        "j) Procuradoria do Estado no Distrito Federal - PEDF;",
        "k) Procuradoria Previdenciária e Financeira - PPF;",
        "l) Procuradoria de Execuções Fiscais - PROEF;",
        "m) Procuradoria do Pessoal Militar - PPM;",
        "n) Câmaras de Prevenção e Resolução Administrativa de Conflitos - CPRACs;",
        "o) Núcleos de Resoluções de Demandas Repetitivas - NRDRs.",
        "VII - ÓRGÃOS DE ATRIBUIÇÃO ESPECIAL:",
        "a) Conselho Gestor de Honorários Advocatícios - CGHA."
]
        itens[k0 + 1:k1] = velhos + [{'t': t, 'nota': alt290} for t in ART4_290]
    # Seção IV-B (arts. 7.º-D e 7.º-E) foi incluída pela LC 290: título e epígrafe também levam a nota
    for k, x in enumerate(itens):
        if x['t'] in ('Seção IV-B', 'SEÇÃO IV-B') and not x.get('nota'):
            x['nota'] = n
            if k + 1 < len(itens) and not itens[k + 1].get('nota') and itens[k + 1]['t'].startswith('Da Coordenadoria de Transparência'):
                itens[k + 1]['nota'] = n
    # art. 22-A, § 3.º
    if not any(x['t'].startswith('§ 3.º O programa de Residência Jurídica') for x in itens):
        k = achar(itens, 'Art. 22-B')
        itens[k:k] = novo(['§ 3.º O programa de Residência Jurídica, coordenado pela Escola Superior de Advocacia Pública - ESAP, será auxiliado por um Diretor Acadêmico, símbolo AD-1, nomeado pelo Procurador-Geral do Estado.'])
    # Capítulo IV do Título II (arts. 22-D e 22-E)
    if not any(x['t'].startswith('Art. 22-D') for x in itens):
        k = achar(itens, 'TÍTULO III')
        itens[k:k] = novo([
            'CAPÍTULO IV', 'DO CONSELHO GESTOR DE HONORÁRIOS ADVOCATÍCIOS E DO REGIME DE HONORÁRIOS',
            'Art. 22-D. A gestão dos honorários advocatícios caberá ao Conselho Gestor de Honorários Advocatícios - CGHA, observados os princípios da transparência, da prestação de contas e do controle interno e externo.',
            '§ 1.º O CGHA será composto por 7 (sete) membros, distribuídos da seguinte forma:',
            'I - 2 (dois) indicados pelo Conselho de Procuradores;',
            'II - 3 (três) indicados, respectivamente, pelos Procuradores do Estado de 1.ª Classe, 2.ª Classe e 3.ª Classe;',
            'III - 2 (dois) indicados pela entidade associativa dos Procuradores do Estado.',
            '§ 2.º Cada membro terá um suplente.',
            '§ 3.º O mandato será de 3 (três) anos, permitida a recondução.',
            '§ 4.º Compete ao CGHA:',
            'I - administrar a conta específica dos honorários;',
            'II - apurar, individualizar, dispor e distribuir os valores e verificar o limite remuneratório;',
            'III - editar normas operacionais sobre as verbas previstas neste Capítulo, as despesas de funcionamento do Conselho e a distribuição, inclusive os critérios de pagamento;',
            'IV - assegurar o controle, a prestação de contas e a transparência, bem como promover a devida publicidade em Portal da Transparência;',
            'V - firmar os contratos, convênios e instrumentos congêneres, com pessoa jurídica de direito público ou privado, necessários à execução desta Lei Complementar;',
            'VI - editar regimento interno e normas complementares para a execução do disposto neste Capítulo.',
            'Art. 22-E. Os honorários advocatícios devidos aos Procuradores do Estado serão depositados em conta específica vinculada ao CGHA e destinados ao seguinte:',
            'I - honorários advocatícios, observado o teto remuneratório, excluídas as verbas indenizatórias previstas em lei ou reconhecidas em precedente qualificado dos Tribunais Superiores;',
            'II - complementação do décimo terceiro salário e do adicional de férias, observado o teto remuneratório constitucional;',
            'III - auxílio-alimentação e auxílio-saúde, ambos de natureza indenizatória;',
            'IV - indenizações decorrentes de despesas de aperfeiçoamento e deslocamento funcional e do exercício cumulativo de atribuições, caso caracterizado o efetivo incremento da atuação primária;',
            'V - aquisição direta de bens móveis e equipamentos tecnológicos utilizados no desempenho das funções de Procuradores e Procuradoras do Estado;',
            'VI - programas de preparação para aposentadoria voltados à transição de carreira e à valorização dos Procuradores e Procuradoras do Estado inativos;',
            'VII - custeio das despesas de gestão, funcionamento e execução das finalidades do CGHA.',
            '§ 1.º Os honorários advocatícios possuem natureza jurídica própria, de caráter extraorçamentário, e não se confundem com receita do Tesouro, podendo ser registrados em controle individualizado por titular, na forma do regulamento.',
            '§ 2.º Os honorários advocatícios e as parcelas indenizatórias previstas neste artigo não se incorporam à remuneração, aos proventos ou à pensão, não integram a base de cálculo previdenciária, não servem de base para outras vantagens nem serão considerados para aposentadoria.',
            '§ 3.º As verbas previstas neste artigo são de titularidade exclusiva dos Procuradores e Procuradoras do Estado e se destinam a conferir suporte ao desempenho funcional, com natureza complementar a outras parcelas legalmente previstas.',
            '§ 4.º O regulamento do CGHA disciplinará os critérios, prioridades, periodicidade e condições de pagamento das parcelas previstas neste artigo, inclusive a aposentados, observando-se a disponibilidade financeira e o registro individualizado.',
            '§ 5.º Em caso de morte, demissão por decisão judicial ou administrativa, ou exoneração de Procurador ou Procuradora do Estado, os valores registrados em controle individualizado serão redistribuídos, conforme regulamento.',
            '§ 6.º Será assegurado ao Procurador ou Procuradora do Estado que vier a falecer auxílio-funeral complementar ao previsto no artigo 77, observados os critérios do §4.º.'])
    n270 = lambda t: mk(t, '(Redação dada pela Lei Complementar nº 270, de 2025)' if t == 'alte' else '(Incluído pela Lei Complementar nº 270, de 2025)', '270', '2025', 'LC')
    x = itens[achar(itens, 'Art. 8.º - Os órgãos de atividades-fim')]
    if 'Superintendentes' not in x['t']:
        x.update(ant=[], orig=x['t'], extra=[], nota=n270('alte'),
                 t='Art. 8.º Os órgãos de atividades-fim serão dirigidos por Procuradores-Chefes e os órgãos de atividades-meio por Superintendentes e Coordenadores.')
    k = achar(itens, 'Art. 22-B')
    if not itens[k + 1]['t'].startswith('Parágrafo único. A unidade será dirigida pelo Superintendente de Gestão Estratégica.'):
        itens.insert(k + 1, {'t': 'Parágrafo único. A unidade será dirigida pelo Superintendente de Gestão Estratégica.', 'nota': n270('acre')})
    # art. 54, § 7.º
    if not any('custeadas pela conta específica' in x['t'] for x in itens):
        k = achar(itens, 'Art. 55 -')
        while k > 0 and not itens[k - 1]['t'].startswith('§'):
            k -= 1
        itens[k:k] = novo(['§ 7.º As vantagens previstas nos incisos VIII, X e XI, assim como outras vantagens eventuais legalmente previstas aos demais agentes públicos estaduais, poderão ser custeadas pela conta específica prevista no art. 22-C, mediante requerimento do interessado.'])


AJUSTES = {'ld122-2019': aj_ld122, 'ld123-2019': aj_ld123, 'lei1639-1983': aj_lei1639}

if __name__ == '__main__':
    for n in sys.argv[1:] or [f[:-4] for f in sorted(os.listdir('fontes/rhnet')) if f.endswith('.txt')]:
        compilar(n)
