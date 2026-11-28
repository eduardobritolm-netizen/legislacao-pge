"""Acha a data e a edição do DOE dos atos citados nas notas dos textos compilados
que não estão na base do site (principalmente decretos de 2019 a 2023).

1. Data: consulta o RHNET/SEAD, um ato por vez, com pausa (o servidor é lento).
2. Edição: consulta o DOE pela data e guarda o link da edição (PDF ou HTML).
Resultado em dados/atos_externos.json; scripts/compilar.py usa esse arquivo para os links.
Salva o progresso a cada ato, então pode ser interrompido e retomado.
"""
import re, json, os, time, glob, html, requests

RH = 'https://rhnet.lunix.com.br/wp-admin/admin-ajax.php'
DOE = 'https://diario.imprensaoficial.am.gov.br'
ARQ = 'dados/atos_externos.json'
MESES = {m: i + 1 for i, m in enumerate('JANEIRO FEVEREIRO MARÇO ABRIL MAIO JUNHO JULHO AGOSTO SETEMBRO OUTUBRO NOVEMBRO DEZEMBRO'.split())}
LIMITE = float(os.environ.get('LIMITE_MIN', '40')) * 60
t0 = time.time()
S = requests.Session()
S.headers['User-Agent'] = 'Mozilla/5.0 (legislacao-pge; coleta lenta)'


def faltantes():
    s = ''.join(open(f, encoding='utf-8').read() for f in glob.glob('textos/compilados/*.html'))
    r = re.findall(r'<span class="nt">\((?:Alterad[oa]|Redação dada|Incluíd[oa]|Revogad[oa]|Renumerad[oa]) pel[oa] (Decreto|Lei Complementar|Lei) nº ([\d.]+), de (\d{4})', html.unescape(s))
    return sorted({({'Decreto': 'DEC', 'Lei': 'LEI', 'Lei Complementar': 'LCP'}[t], n.replace('.', ''), a) for t, n, a in r})


def rhnet(sig, n, a):
    p = {'xsl_file': 'consulta_ato.xsl', 'proc_name': 'pkg_textual.ResultadoConsulta', 'xsl_base': '13', 'ora_piBase': '13',
         'ora_psSigla': sig, 'action': 'send_form', 'ora_psNumero': n, 'ora_psAno': a, 'ora_psOrgao': '', 'ora_psTexto': '',
         ('DEC2' if sig == 'DEC' else 'LEI2'): sig}
    try:
        t = S.get(RH, params=p, timeout=90).text
    except Exception:
        return None
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    nf = f'{int(n):,}'.replace(',', '.')
    m = re.search(r'((?:DECRETO|LEI COMPLEMENTAR|LEI)\s+N\.?\s*º?\s*' + re.escape(nf) + r',\s*DE\s*(\d{1,2})º?\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4}))', t)
    if not m:
        return None
    return {'t': re.sub(r'\s+', ' ', m.group(1)), 'd': f'{m.group(4)}-{MESES.get(m.group(3), 0):02d}-{int(m.group(2)):02d}'}


def edicoes(data):
    try:
        j = S.get(f'{DOE}/apifront/portal/edicoes/edicoes_from_data/{data}', timeout=60).json()
        return [i['id'] for i in j.get('itens', [])]
    except Exception:
        return []


def main():
    base = json.load(open(ARQ, encoding='utf-8')) if os.path.exists(ARQ) else {}
    for sig, n, a in faltantes():
        k = f'{sig}-{n}-{a}'
        if k in base and base[k].get('d') and base[k].get('ed') is not None:
            continue
        if base.get(k, {}).get('tent', 0) >= 3:
            continue
        if time.time() - t0 > LIMITE:
            print('limite de tempo; continua na próxima execução'); break
        r = None
        for s2, a2 in [(sig, a), ('LEI' if sig == 'DEC' else 'DEC', a), (sig, str(int(a) + 1))]:
            r = rhnet(s2, n, a2)
            time.sleep(3)
            if r:
                r['sig'] = s2
                break
        if not r:
            base[k] = {'tent': base.get(k, {}).get('tent', 0) + 1}
        else:
            r['ed'] = edicoes(r['d'])
            base[k] = r
        print(k, base[k], flush=True)
        json.dump(base, open(ARQ, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('total', len(base), 'com data', sum(1 for v in base.values() if v.get('d')))


if __name__ == '__main__':
    main()
