"""Coleta normas do Diário Oficial do AM (HTML, 2020+) e do SAPL da ALEAM (2019+).
Gera dados/doe.json e dados/sapl.json. Roda no GitHub Actions."""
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
NOME = {"L": "LEI", "LC": "LEI COMPLEMENTAR", "DL": "DECRETO LEGISLATIVO", "RL": "RESOLUÇÃO LEGISLATIVA",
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
TIT = re.compile(r"^(LEI COMPLEMENTAR|LEI DELEGADA|LEI PROMULGADA|EMENDA CONSTITUCIONAL|LEI|DECRETO)\s+N[.º°o]*\s*([\d.]+)\s*,?\s*DE\s+(\d{1,2})\s*(?:º|°)?\s+DE\s+([A-ZÇ]+)\s+DE\s+(\d{4})", re.I)
TP = {"LEI COMPLEMENTAR": "LC", "LEI DELEGADA": "LD", "LEI PROMULGADA": "LPR", "EMENDA CONSTITUCIONAL": "EC", "LEI": "L", "DECRETO": "D"}
FIM = re.compile(r"(FAÇO SABER|O GOVERNADOR|O VICE-GOVERNADOR|O PRESIDENTE|A MESA DIRETORA|DECRETA\s*:|CONSIDERANDO)", re.I)

def pasta_de(a):
    for li in a.find_parents("li"):
        s = li.find("span", class_="folder", recursive=False)
        if s:
            return s.get_text(" ", strip=True)
    return ""

def ementa(mid, titulo):
    r = get(f"{DOE}/apifront/portal/edicoes/publicacoes_ver_conteudo/{mid}")
    if not r:
        return ""
    txt = re.sub(r"\s+", " ", BeautifulSoup(r.text, "html.parser").get_text(" ")).strip()
    m = TIT.search(txt)
    resto = txt[m.end():] if m else txt
    f = FIM.search(resto)
    e = (resto[:f.start()] if f else resto[:400]).strip(" .,-–")
    return e[:600]

def edicao(eid):
    r = get(f"{DOE}/portal/visualizacoes/view_html_diario/{eid}")
    if not r:
        return None
    soup = BeautifulSoup(r.text, "html.parser")
    itens = []
    for a in soup.select("a.linkMateria"):
        pasta = pasta_de(a)
        if not PASTAS.search(pasta):
            continue
        titulo = re.sub(r"^#\d+\s*-\s*", "", a.get_text(" ", strip=True))
        m = TIT.search(titulo)
        if not m:
            continue
        tipo, num, dia, mes, ano = m.groups()
        tp = TP[tipo.upper()]
        mesn = MESN.get(mes.upper())
        if not mesn:
            continue
        mid = a.get("data-materia-id")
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

if __name__ == "__main__":
    os.makedirs("dados", exist_ok=True)
    coletar_sapl()
    coletar_doe()
