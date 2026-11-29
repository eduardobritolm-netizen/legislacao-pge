"""Coleta normas do SAPL/ALEAM (desde 1852, conforme acervo), Legisla.AM e Diário Oficial (conforme cobertura disponível).
Gera dados/doe.json, dados/legisla.json e dados/sapl.json. Roda no GitHub Actions."""
import json, os, re, time, datetime, concurrent.futures as cf
import requests
from bs4 import BeautifulSoup

DOE = "https://diario.imprensaoficial.am.gov.br"
SAPL = "https://sapl.al.am.leg.br"
S = requests.Session()
S.headers["User-Agent"] = "legislacao-pge-am (coleta de atos normativos)"
MES = ["JANEIRO","FEVEREIRO","MARÇO","ABRIL","MAIO","JUNHO","JULHO","AGOSTO","SETEMBRO","OUTUBRO","NOVEMBRO","DEZEMBRO"]
MESN = {m: i + 1 for i, m in enumerate(MES)}

def get(url, tries=4):
    for i in range(tries):
        try:
            r = S.get(url, timeout=60)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return None

def carregar(path, padrao):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao

def salvar(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))

# ---------------- SAPL ----------------
ST = {1: "L", 2: "LC", 3: "DL", 4: "RL", 5: "LPR", 6: "EC", 9: "LD"}
NOME = {"D": "DECRETO", "L": "LEI", "LC": "LEI COMPLEMENTAR", "DL": "DECRETO LEGISLATIVO", "RL": "RESOLUÇÃO LEGISLATIVA",
        "LPR": "LEI PROMULGADA", "EC": "EMENDA CONSTITUCIONAL", "LD": "LEI DELEGADA"}

def fmt_num(n):
    return f"{int(n):,}".replace(",", ".") if str(n).isdigit() else str(n)

def normalizar_norma_sapl(x):
    tipo = x.get("tipo")
    # A API pode representar o tipo como inteiro ou como objeto relacionado.
    if isinstance(tipo, dict):
        tipo = tipo.get("id") or tipo.get("pk")
    try:
        tipo = int(tipo)
    except (TypeError, ValueError):
        return None
    tp = ST.get(tipo)
    data = x.get("data")
    if not tp or not data or not x.get("id") or x.get("numero") is None:
        return None
    try:
        a, m, d = data.split("-")
        mes = MES[int(m)-1]
    except (ValueError, IndexError):
        return None
    return {"id": f"sapl{x['id']}", "tp": tp, "n": str(x["numero"]), "a": int(a),
            "t": f"{NOME[tp]} N.º {fmt_num(x['numero'])}, DE {int(d)} DE {mes} DE {a}",
            "e": x.get("ementa") or "", "d": data, "pdf": x.get("texto_integral"),
            "url": f"{SAPL}/norma/{x['id']}", "fonte": "SAPL"}

def paginar_sapl(url_base, acumulado):
    pagina = 1
    while True:
        r = get(f"{url_base}&page_size=100&page={pagina}")
        if not r:
            log("SAPL: falha de consulta", url_base, "página", pagina)
            break
        try:
            j = r.json()
        except ValueError:
            log("SAPL: resposta não JSON", url_base, "página", pagina)
            break
        for bruto in j.get("results", []):
            norma = normalizar_norma_sapl(bruto)
            if norma:
                acumulado[norma["id"]] = norma
        pag = j.get("pagination") or {}
        total = pag.get("total_pages")
        if not total or pagina >= int(total):
            break
        pagina += 1

def coletar_sapl():
    por_id = {}
    # Varredura histórica por ano, preservada para todas as espécies.
    for ano in range(1852, datetime.date.today().year + 1):
        paginar_sapl(f"{SAPL}/api/norma/normajuridica/?ano={ano}", por_id)

    # Segunda varredura independente: tipo 9 (Lei Delegada), sem filtro anual.
    # Isso recupera registros que eventualmente não aparecem na consulta segmentada por ano.
    antes_ld = sum(1 for x in por_id.values() if x.get("tp") == "LD")
    paginar_sapl(f"{SAPL}/api/norma/normajuridica/?tipo=9", por_id)
    depois_ld = sum(1 for x in por_id.values() if x.get("tp") == "LD")
    out = sorted(por_id.values(), key=lambda x: x["d"], reverse=True)
    salvar("dados/sapl.json", out)
    leis_delegadas = [x for x in out if x.get("tp") == "LD"]
    salvar("dados/leis-delegadas-sapl.json", leis_delegadas)
    log("SAPL (1852 em diante, conforme acervo disponível):", len(out))
    log("SAPL/ALEAM — Leis Delegadas (base específica):", len(leis_delegadas),
        "| encontradas na varredura adicional:", max(0, depois_ld - antes_ld))

# ---------------- DOE ----------------
PASTAS = re.compile(r"^(Leis|Leis Ordin|Leis Complement|Leis Delegad|Leis Promulgad|Decretos Numerados|Emendas)", re.I)
TIT = re.compile(r"^(LEI COMPLEMENTAR|LEI DELEGADA|LEI PROMULGADA|EMENDA CONSTITUCIONAL|DECRETO LEGISLATIVO|LEI|DECRETO)\s+N\.?\s*[º°o]?\.?\s*([\d.]+)\s*,?\s*DE\s+(\d{1,2})\s*(?:º|°)?\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4})", re.I)
TP = {"DECRETO LEGISLATIVO": "DL", "LEI COMPLEMENTAR": "LC", "LEI DELEGADA": "LD", "LEI PROMULGADA": "LPR", "EMENDA CONSTITUCIONAL": "EC", "LEI": "L", "DECRETO": "D"}
FIM = re.compile(r"(FAÇO SABER|O PROCURADOR|A PROCURADORA|O SUBPROCURADOR|A SUBPROCURADORA|O CONSELHO|O GOVERNADOR|O VICE-GOVERNADOR|O PRESIDENTE|A MESA DIRETORA|DECRETA\s*:|CONSIDERANDO)", re.I)

def caminho(a):
    p = []
    for li in a.find_parents("li"):
        s = li.find("span", class_="folder", recursive=False)
        if s:
            p.insert(0, s.get_text(" ", strip=True))
    return p

def pasta_de(a):
    p = caminho(a)
    return p[-1] if p else ""

PGE = re.compile(r"Procuradoria.?Geral do Estado", re.I)
PGE_PASTA = re.compile(r"^(Portarias|Resolu|Instru)", re.I)
ATO = re.compile(r"^(PORTARIA|RESOLU[ÇC][ÃA]O|INSTRU[ÇC][ÃA]O NORMATIVA)\s*(?:CONJUNTA\s*)?N[.º°o]*\s*\.?\s*([\d.]+)\s*/\s*(\d{4})\s*[-–]?\s*([A-Z/]*)", re.I)

def data_edicao(eid):
    r = get(f"{DOE}/apifront/portal/edicoes/busca_edicao/{eid}")
    try:
        return r.json()["Edicao"]["data"]
    except Exception:
        return None

# ---------------- tempo, progresso e textos ----------------
INICIO = time.time()
LIMITE = 5 * 3600  # para por volta de 5h e grava o que já tem

def tempo_ok():
    return time.time() - INICIO < LIMITE

def log(*a):
    print(f"[{int((time.time()-INICIO)/60):>3} min]", *a, flush=True)

PERMITIDAS = {"p", "b", "strong", "i", "em", "u", "br", "table", "thead", "tbody", "tr", "td", "th",
              "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "li", "sup", "sub", "blockquote"}

def limpar_html(no):
    """Mantém só marcação de texto (parágrafos, negrito, tabelas). Remove scripts, estilos, imagens e links."""
    for t in no.find_all(["script", "style", "img", "iframe", "object", "button", "form", "input"]):
        t.decompose()
    def manter(t):
        a = {k: v for k, v in t.attrs.items() if k in ("colspan", "rowspan")}
        al = re.search(r"text-align\s*:\s*(center|right|justify)", str(t.get("style", "")) + " " + str(t.get("align", "")) and str(t.get("style", "")), re.I)
        if al:
            a["style"] = f"text-align:{al.group(1).lower()}"
        elif str(t.get("align", "")).lower() in ("center", "right", "justify"):
            a["style"] = f"text-align:{t.get('align').lower()}"
        return a
    for t in no.find_all(True):
        if t.name in PERMITIDAS:
            t.attrs = manter(t)
        else:
            t.unwrap()
    no.attrs = {}
    no.name = "div"
    html = str(no)
    html = re.sub(r"(<p>\s*(&nbsp;|\xa0)?\s*</p>\s*)+", "", html)
    return html.strip()

def salvar_texto(xid, html):
    if not html or len(html) < 80:
        return None
    os.makedirs("textos", exist_ok=True)
    caminho_txt = f"textos/{xid}.html"
    with open(caminho_txt, "w", encoding="utf-8") as f:
        f.write(html)
    return caminho_txt

def resumo(txt, achado):
    resto = txt[achado.end():] if achado else txt
    f = FIM.search(resto)
    e = (resto[:f.start()] if f else resto[:400]).strip(" .,-–")
    if len(e) < 25:
        r2 = re.search(r"RESOLVE\s*:?(.{20,400}?)(?:\bArt\.\s*2|CIENTIFIQUE|PUBLIQUE|REGISTRE|$)", txt, re.I)
        if r2:
            e = r2.group(1).strip(" .,-–:")
    if len(e) < 25:
        e = resto[:250].strip(" .,-–:")
    return e[:600]

def detalhar_doe(x):
    """Ementa e, exceto decretos, o texto integral da matéria do DOE."""
    r = get(f"{DOE}/apifront/portal/edicoes/publicacoes_ver_conteudo/{x['mid']}")
    if not r:
        return
    soup = BeautifulSoup(r.text, "html.parser")
    txt = re.sub(r"\s+", " ", soup.get_text(" ")).strip()
    x["e"] = resumo(txt, TIT.search(txt) or ATO.search(txt))
    if x["tp"] != "D":
        c = salvar_texto(x["id"], limpar_html(soup))
        if c:
            x["txt"] = c

def edicao(eid):
    r = get(f"{DOE}/portal/visualizacoes/view_html_diario/{eid}")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    itens = []
    data = None
    for a in soup.select("a.linkMateria"):
        cam = caminho(a)
        pasta = cam[-1] if cam else ""
        titulo = re.sub(r"^#\d+\s*-\s*", "", a.get_text(" ", strip=True))
        mid = a.get("data-materia-id")
        if PGE.search(" > ".join(cam)) and PGE_PASTA.search(pasta):
            m = ATO.search(titulo)
            if not m:
                continue
            tipo, num, ano, sigla = m.groups()
            if data is None:
                data = data_edicao(eid) or f"{ano}-01-01"
            tp = "P" if tipo.upper().startswith("PORT") else ("IN" if tipo.upper().startswith("INSTR") else "R")
            sig = sigla.strip("-/ ").upper()
            itens.append({"id": f"doe{mid}", "tp": tp, "n": num.replace(".", "") + (f"-{sig}" if sig else ""), "a": int(ano),
                          "t": f"{ {'P': 'PORTARIA', 'R': 'RESOLUÇÃO', 'IN': 'INSTRUÇÃO NORMATIVA'}[tp]} N.º {num}/{ano}" + (f"-{sig}" if sig else ""),
                          "e": "", "d": data, "mid": mid,
                          "url": f"{DOE}/ver-html/{eid}/#e:{eid}/m:{mid}", "fonte": "DOE"})
            continue
        if not PASTAS.search(pasta):
            continue
        m = TIT.search(titulo)
        if not m:
            continue
        tipo, num, dia, mes, ano = m.groups()
        tp = TP[tipo.upper()]
        mesn = MESN.get(mes.upper())
        if not mesn:
            continue
        itens.append({"id": f"doe{mid}", "tp": tp, "n": num.replace(".", ""), "a": int(ano),
                      "t": f"{tipo.upper()} N.º {num}, DE {int(dia)} DE {mes.upper()} DE {ano}",
                      "e": "", "d": f"{ano}-{mesn:02d}-{int(dia):02d}", "mid": mid,
                      "url": f"{DOE}/ver-html/{eid}/#e:{eid}/m:{mid}", "fonte": "DOE"})
    return itens

def coletar_doe():
    base = carregar("dados/doe.json", {"ultima": 15990, "itens": []})
    ult = get(f"{DOE}/apifront/portal/edicoes/ultimas_edicoes").json()["itens"]
    fim = max(i["id"] for i in ult)
    ids = list(range(base["ultima"] + 1, fim + 1))
    log("DOE: edições a processar:", len(ids))
    vistos = {x["id"] for x in base["itens"]}
    ultima = base["ultima"]
    novos = []
    for i in range(0, len(ids), 60):
        if not tempo_ok():
            log("DOE: limite de tempo; continua na próxima execução")
            break
        bloco = ids[i:i + 60]
        with cf.ThreadPoolExecutor(6) as ex:
            for res in ex.map(edicao, bloco):
                for x in res or []:
                    if x["id"] not in vistos:
                        vistos.add(x["id"])
                        novos.append(x)
        ultima = bloco[-1]
        log(f"DOE: até a edição {ultima} ({len(novos)} atos novos)")
    itens = base["itens"] + novos
    # detalhes: ementa dos novos e texto integral (exceto decretos) que ainda falte
    ids_novos = {x["id"] for x in novos}
    pend = [x for x in itens if x["id"] in ids_novos or (x["tp"] != "D" and not x.get("txt"))]
    log("DOE: matérias a detalhar:", len(pend))
    for i in range(0, len(pend), 300):
        if not tempo_ok():
            log("DOE: limite de tempo nos detalhes; continua na próxima execução")
            break
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(detalhar_doe, pend[i:i + 300]))
        log(f"DOE: detalhes {min(i + 300, len(pend))}/{len(pend)}")
    itens.sort(key=lambda x: x["d"], reverse=True)
    salvar("dados/doe.json", {"ultima": ultima, "itens": itens})
    log("DOE total:", len(itens))

# ---------------- LEGISLA ----------------
LEGISLA = "https://legisla.imprensaoficial.am.gov.br"
LTIPOS = {12: "L", 10: "LC", 11: "LD", 41534: "LPR", 41533: "EC", 41535: "DL", 41536: "D"}

def detalhar_legisla(x):
    r = get(x["url"])
    if not r:
        return
    m = BeautifulSoup(r.text, "html.parser").select_one("div.materia")
    if not m:
        return
    txt = re.sub(r"\s+", " ", m.get_text(" ")).strip()
    if not x.get("e"):
        x["e"] = resumo(txt, TIT.search(txt))
    if x["tp"] != "D" and not x.get("txt"):
        c = salvar_texto(x["id"], limpar_html(m))
        if c:
            x["txt"] = c

def coletar_legisla():
    base = {x["id"]: x for x in carregar("dados/legisla.json", [])}
    todos = {}
    for tid in LTIPOS:
        for ano in range(2019, datetime.date.today().year + 1):
            p = 1
            while p < 200 and tempo_ok():
                r = get(f"{LEGISLA}/diario_am/{tid}/{ano}?page={p}")
                if not r:
                    break
                lis = BeautifulSoup(r.text, "html.parser").select("li.item-li")
                if not lis:
                    break
                for li in lis:
                    a = li.find("a", href=re.compile(r"/diario_am/\d+/\d{4}/\d+/\d+"))
                    h5 = li.find("h5")
                    if not a or not h5:
                        continue
                    href = a["href"] if a["href"].startswith("http") else LEGISLA + a["href"]
                    lid = "leg" + href.rstrip("/").split("/")[-1]
                    tit = re.sub(r"\s+", " ", h5.get_text(" ", strip=True))
                    m = TIT.search(tit)
                    if not m:
                        continue
                    tipo, num, dia, mes, a_ = m.groups()
                    mesn = MESN.get(mes.upper())
                    if not mesn:
                        continue
                    tp = TP[tipo.upper()]  # o tipo vem do título, não da seção do Legisla
                    x = base.get(lid, {})
                    x.update({"id": lid, "tp": tp, "n": num.replace(".", ""), "a": int(a_),
                              "t": f"{tipo.upper()} N.º {num}, DE {int(dia)} DE {mes.upper()} DE {a_}",
                              "d": f"{a_}-{mesn:02d}-{int(dia):02d}", "url": href, "fonte": "Legisla"})
                    x.setdefault("e", "")
                    todos[lid] = x
                p += 1
        log(f"Legisla: tipo {tid} listado ({len(todos)} normas até agora)")
    if not tempo_ok():
        # listagem incompleta: preserva o que já existia
        for k, v in base.items():
            todos.setdefault(k, v)
    pend = [x for x in todos.values() if not x.get("e") or (x["tp"] != "D" and not x.get("txt"))]
    log("Legisla: normas a detalhar:", len(pend))
    for i in range(0, len(pend), 300):
        if not tempo_ok():
            log("Legisla: limite de tempo; continua na próxima execução")
            break
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(detalhar_legisla, pend[i:i + 300]))
        log(f"Legisla: detalhes {min(i + 300, len(pend))}/{len(pend)}")
    itens = sorted(todos.values(), key=lambda x: x["d"], reverse=True)
    salvar("dados/legisla.json", itens)
    log("Legisla total:", len(itens))

if __name__ == "__main__":
    os.makedirs("dados", exist_ok=True)
    coletar_sapl()
    coletar_legisla()
    coletar_doe()
