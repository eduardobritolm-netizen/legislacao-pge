"""Gera texto compilado (padrão Planalto) a partir do texto consolidado do RHNET/SEAD.

Uso: python scripts/compilar.py <norma>   (ex.: ld122-2019, ld123-2019)
Lê  fontes/rhnet/<norma>.txt  e grava  textos/compilados/<norma>.html
Ajustes específicos de cada norma (erros do RHNET, alterações ainda não registradas lá)
ficam em AJUSTES, no fim deste arquivo.
"""
import re, html, sys, json, os

e = html.escape
TIPOS = {'Lei Complementar': 'LC', 'Lei Delegada': 'LD', 'Lei': 'L', 'Decreto': 'D', 'Emenda Constitucional': 'EC'}
NOTA = re.compile(r'(alterad[oa]|acrescid[oa]|revogad[oa]|inclu[íi]d[oa]|renumerad[oa])\b.*?'
                  r'(Lei Complementar|Lei Delegada|Lei|Decreto|Emenda Constitucional) nº ([\d.]+)/(\d{4})', re.I)
ROT = {'alte': 'Redação dada', 'acre': 'Incluído', 'incl': 'Incluído', 'revo': 'Revogado', 'renu': 'Renumerado'}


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
    tipo, n, a = m.group(2), m.group(3), m.group(4)
    tipo = {k.lower(): k for k in TIPOS}[tipo.lower()]
    return {'tipo': k, 'txt': f'({ROT[k]} pel{"o" if tipo == "Decreto" else "a"} {tipo} nº {n}, de {a})',
            'id': IX.get((TIPOS[tipo], n.replace('.', ''), a)), 'url': externo(tipo, n, a)}


def mk(tipo, txt, n, a, t='L'):
    return {'tipo': tipo, 'txt': txt, 'id': IX.get((t, n.replace('.', ''), a)), 'url': externo(t, n, a)}


def anota(s):
    n = nota(s)
    if n:
        n['txt'] = n['txt'].replace('(Redação dada', '(Alterada').replace('(Incluído', '(Incluída').replace('(Revogado', '(Revogada')
    return n


def lk(no):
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


def corpo(L):
    itens, i = [], 0
    while i < len(L):
        l = L[i]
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
                    if i + 1 < len(L) and NOTA.search(L[i]) and (' do art' in L[i] or 'caput' in L[i].lower() or 'Subseção' in L[i] or 'Seção' in L[i]):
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
        if l:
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


def html_corpo(itens):
    H = []
    for x in itens:
        t = x['t']; c = cls(t); no = x.get('nota')
        if not no:
            H.append(f'<p class="{c}"{ancora(t)}>{e(t)}</p>'); continue
        if x.get('orig') and not (no['tipo'] == 'alte' and not x.get('ant') and mesmo(x['orig'], t)):
            H.append(f'<p class="{c} old"><strike>{e(x["orig"])}</strike></p>')
        if no['tipo'] == 'revo' and not x.get('orig') and x.get('ant'):
            n2, t2 = x['ant'][-1]
            H.append(f'<p class="{c}"><strike>{e(t2)}</strike> {lk(n2)} {lk(no)}</p>'); continue
        for n2, t2 in x.get('ant', []):
            H.append(f'<p class="{c} old"><strike>{e(t2)}</strike> {lk(n2)}</p>')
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
.comp .tab th{background:#eef2f7}.comp .tab td:first-child{text-align:center;width:6em}.comp .notas{font-size:.85em;margin:.2em 0}.comp .nc{color:#666}</style>'''


def compilar(norma):
    corpo_l, anexo_l = ler(f'fontes/rhnet/{norma}.txt')
    itens = corpo(corpo_l)
    aj = AJUSTES.get(norma)
    extra = {}
    if aj:
        extra = aj(itens) or {}
    H = html_corpo(itens)
    if anexo_l:
        H += anexo(anexo_l, extra)
    cab = ('<p class="cab"><b>Texto compilado</b> — redações anteriores aparecem <strike>riscadas</strike>, seguidas do ato que as alterou '
           '(com link, quando o ato está na base). Fontes: texto original (Legisla/DOE), notas remissivas do RHNET/SEAD e atos alteradores '
           'publicados no DOE/SAPL. Este texto não substitui o publicado no Diário Oficial.</p>')
    os.makedirs('textos/compilados', exist_ok=True)
    out = f'textos/compilados/{norma}.html'
    open(out, 'w', encoding='utf-8').write(CSS + '<div class="comp">' + cab + '\n' + '\n'.join(H) + '</div>\n')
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
        '1': [A('6.105', '2022', '(Alterada pela Lei nº 6.105, de 2022: cargo de Secretário Executivo de Projetos Especiais transferido à SEGOV)')],
        '20': [A('7.404', '2025', '(Alterada pela Lei nº 7.404, de 2025: cargos transferidos à SEPcD)'), A('7.741', '2025', '(Alterada pela Lei nº 7.741, de 2025: 7 cargos criados para o MEPCT)')],
        '23': [A('7.814', '2025', '(Alterada pela Lei nº 7.814, de 2025: 14 Assessores I e 12 Assessores II criados)')],
        '26': [A('5.733', '2021', '(Alterada pela Lei nº 5.733, de 2021: Assessor I transformado em Coordenador da CORE)')],
        '30': [A('6.780', '2024', '(Alterada pela Lei nº 6.780, de 2024)')],
        '37': [A('6.868', '2024', '(Alterada pela Lei nº 6.868, de 2024: acrescida Tabela de Funções Gratificadas)')],
        '45': [A('7.290', '2025', '(Alterada pela Lei nº 7.290, de 2025: 1 Chefe de Departamento e 1 Subgerente criados)')],
        'nova:61': [mk('acre', '(Incluída pela Lei nº 7.404, de 2025 — SEPcD)', '7.404', '2025')],
    }


AJUSTES = {'ld122-2019': aj_ld122, 'ld123-2019': aj_ld123}

if __name__ == '__main__':
    for n in sys.argv[1:] or [f[:-4] for f in sorted(os.listdir('fontes/rhnet')) if f.endswith('.txt')]:
        compilar(n)
