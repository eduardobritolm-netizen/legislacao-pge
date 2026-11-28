"""Coleta normas do Diário Oficial do AM (HTML, 2020+), do Legisla.AM e do SAPL da ALEAM (2019+).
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

def coletar_sapl():
    out = []
    for ano in range(2019, datetime.date.today().year + 1):
        p = 1
        while True:
            r = get(f"{SAPL}/api/norma/normajuridica/?ano={ano}&page_size=100&page={p}")
            if not r:
                break
            j = r.json()
            for x in j["results"]:
                tp = ST.get(x["tipo"])
                if not tp or not x.get("data"):
                    continue
                a, m, d = x["data"].split("-")
                out.append({"id": f"sapl{x['id']}", "tp": tp, "n": str(x["numero"]), "a": int(a),
                            "t": f"{NOME[tp]} N.º {fmt_num(x['numero'])}, DE {int(d)} DE {MES[int(m)-1]} DE {a}",
                            "e": x.get("ementa") or "", "d": x["data"], "pdf": x.get("texto_integral"),
                            "url": f"{SAPL}/norma/{x['id']}", "fonte": "SAPL"})
            if p >= j["pagination"]["total_pages"]:
                break
            p += 1
    out.sort(key=lambda x: x["d"], reverse=True)
    salvar("dados/sapl.json", out)
    print("SAPL:", len(out))

# ---------------- DOE ----------------
PASTAS = re.compile(r"^(Leis|Leis Ordin|Leis Complement|Leis Delegad|Leis Promulgad|Decretos Numerados|Emendas)", re.I)
TIT = re.compile(r"^(LEI COMPLEMENTAR|LEI DELEGADA|LEI PROMULGADA|EMENDA CONSTITUCIONAL|LEI|DECRETO)\s+N\.?\s*[º°o]?\.?\s*([\d.]+)\s*,?\s*DE\s+(\d{1,2})\s*(?:º|°)?\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4})", re.I)
TP = {"LEI COMPLEMENTAR": "LC", "LEI DELEGADA": "LD", "LEI PROMULGADA": "LPR", "EMENDA CONSTITUCIONAL": "EC", "LEI": "L", "DECRETO": "D"}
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

def ementa(mid, titulo):
    r = get(f"{DOE}/apifront/portal/edicoes/publicacoes_ver_conteudo/{mid}")
    if not r:
        return ""
    txt = re.sub(r"\s+", " ", BeautifulSoup(r.text, "html.parser").get_text(" ")).strip()
    m = TIT.search(txt) or ATO.search(txt)
    resto = txt[m.end():] if m else txt
    f = FIM.search(resto)
    e = (resto[:f.start()] if f else resto[:400]).strip(" .,-–")
    if len(e) < 25:
        r2 = re.search(r"RESOLVE\s*:?(.{20,400}?)(?:\bArt\.\s*2|CIENTIFIQUE|PUBLIQUE|$)", txt, re.I)
        if r2:
            e = r2.group(1).strip(" .,-–:")
    return e[:600]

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
    print("Edições a processar:", len(ids))
    novos = []
    with cf.ThreadPoolExecutor(6) as ex:
        for res in ex.map(edicao, ids):
            if res:
                novos.extend(res)
    vistos = {x["id"] for x in base["itens"]}
    novos = [x for x in novos if x["id"] not in vistos]
    print("Atos novos:", len(novos))
    with cf.ThreadPoolExecutor(6) as ex:
        for x, e in zip(novos, ex.map(lambda x: ementa(x["mid"], x["t"]), novos)):
            x["e"] = e
    itens = base["itens"] + novos
    itens.sort(key=lambda x: x["d"], reverse=True)
    salvar("dados/doe.json", {"ultima": fim, "itens": itens})
    print("DOE total:", len(itens))

# ---------------- LEGISLA ----------------
LEGISLA = "https://legisla.imprensaoficial.am.gov.br"
LTIPOS = {12: "L", 10: "LC", 11: "LD", 41534: "LPR", 41533: "EC", 41535: "DL", 41536: "D"}

def legisla_ementa(url):
    r = get(url)
    if not r:
        return ""
    m = BeautifulSoup(r.text, "html.parser").select_one("div.materia")
    if not m:
        return ""
    txt = re.sub(r"\s+", " ", m.get_text(" ")).strip()
    t = TIT.search(txt)
    resto = txt[t.end():] if t else txt
    f = FIM.search(resto)
    return (resto[:f.start()] if f else resto[:400]).strip(" .,-–")[:600]

def coletar_legisla():
    base = carregar("dados/legisla.json", [])
    vistos = {x["id"]: x for x in base}
    novos = []
    for tid, tp in LTIPOS.items():
        for ano in range(2019, datetime.date.today().year + 1):
            p = 1
            while p < 200:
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
                    if lid in vistos:
                        continue
                    tit = re.sub(r"\s+", " ", h5.get_text(" ", strip=True))
                    m = TIT.search(tit)
                    if not m:
                        continue
                    _, num, dia, mes, a_ = m.groups()
                    mesn = MESN.get(mes.upper())
                    if not mesn:
                        continue
                    x = {"id": lid, "tp": tp, "n": num.replace(".", ""), "a": int(a_),
                         "t": f"{NOME.get(tp, 'DECRETO')} N.º {num}, DE {int(dia)} DE {mes.upper()} DE {a_}",
                         "e": "", "d": f"{a_}-{mesn:02d}-{int(dia):02d}", "url": href, "fonte": "Legisla"}
                    vistos[lid] = x
                    novos.append(x)
                p += 1
    print("Legisla novos:", len(novos))
    with cf.ThreadPoolExecutor(6) as ex:
        for x, e in zip(novos, ex.map(lambda x: legisla_ementa(x["url"]), novos)):
            x["e"] = e
    itens = sorted(vistos.values(), key=lambda x: x["d"], reverse=True)
    salvar("dados/legisla.json", itens)
    print("Legisla total:", len(itens))

if __name__ == "__main__":
    os.makedirs("dados", exist_ok=True)
    coletar_sapl()
    coletar_legisla()
    coletar_doe()
