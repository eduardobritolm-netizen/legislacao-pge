"""Sincroniza o catálogo editorial com os registros coletados nas fontes oficiais.

Não altera nem infere situação jurídica. Preserva registros e metadados já existentes,
associa fontes pelo tipo/número/ano e incorpora novas normas ao catálogo.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = ROOT / "dados/catalogo.json"
FONTES = {
    "SAPL": ROOT / "dados/sapl.json",
    "Legisla": ROOT / "dados/legisla.json",
    "DOE": ROOT / "dados/doe.json",
}
CAMPO_FONTE = {"SAPL": "urlsapl", "Legisla": "legisla", "DOE": "doe"}


def ler(path, padrao):
    if not path.exists():
        return padrao
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def chave(x):
    tipo = str(x.get("tp", "")).upper()
    numero = re.sub(r"\D", "", str(x.get("n", "")))
    ano = x.get("a") or (str(x.get("d", ""))[:4])
    if not tipo or not numero or not ano:
        return None
    return f"{tipo}-{numero}-{ano}"


def registros(path, fonte):
    raw = ler(path, {"itens": []} if fonte == "DOE" else [])
    items = raw.get("itens", []) if fonte == "DOE" and isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError(f"Formato inesperado em {path}")
    return [(x, fonte) for x in items if isinstance(x, dict)]


def main():
    catalogo = ler(CATALOGO, [])
    if not isinstance(catalogo, list):
        raise ValueError("dados/catalogo.json deve conter uma lista")

    por_chave = {}
    for item in catalogo:
        k = chave(item)
        if k:
            por_chave[k] = item

    adicionados = 0
    associados = 0
    sem_chave = 0
    for nome_fonte, path in FONTES.items():
        for origem, _ in registros(path, nome_fonte):
            k = chave(origem)
            if not k:
                sem_chave += 1
                continue
            destino = por_chave.get(k)
            if destino is None:
                destino = dict(origem)
                destino.setdefault("id", origem.get("id") or f"auto-{k.lower().replace('-', '-')}")
                catalogo.append(destino)
                por_chave[k] = destino
                adicionados += 1
            else:
                associados += 1

            campo = CAMPO_FONTE[nome_fonte]
            url = origem.get("url")
            if url:
                destino.setdefault(campo, url)
            # Preserva a redação/ementa editorial já existente; completa apenas lacunas.
            for attr in ("e", "pdf", "txt", "mid"):
                if not destino.get(attr) and origem.get(attr):
                    destino[attr] = origem[attr]
            fontes_anteriores = set(str(destino.get("fontes", "")).split("|")) if destino.get("fontes") else set()
            fontes_anteriores.add(nome_fonte)
            destino["fontes"] = "|".join(sorted(fontes_anteriores))
            if not destino.get("fonte"):
                destino["fonte"] = nome_fonte

    # Correções editoriais conferidas (ex.: ementa truncada na coleta) passam a valer no próprio catálogo.
    correcoes = ler(ROOT / "dados/correcoes-editoriais.json", {}).get("normas", {})
    corrigidos = 0
    for item in catalogo:
        for campo, valor in correcoes.get(item.get("id"), {}).items():
            if item.get(campo) != valor:
                item[campo] = valor
                corrigidos += 1
    print(f"Correções editoriais aplicadas ao catálogo: {corrigidos}")

    catalogo.sort(key=lambda x: (str(x.get("d", "")), str(x.get("t", ""))), reverse=True)
    CATALOGO.write_text(json.dumps(catalogo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Catálogo sincronizado: {len(catalogo)} registros; {adicionados} novos; "
          f"{associados} associações a registros existentes; {sem_chave} sem chave normativa.")


if __name__ == "__main__":
    main()
