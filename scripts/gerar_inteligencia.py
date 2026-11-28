"""Gera alertas de novas publicações e triagem temática de interesse da PGE-AM.

A situação jurídica das normas é deliberadamente curada por revisão humana em
dados/situacao-juridica.json. Esta rotina nunca presume vigência ou revogação.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "catalogo": ROOT / "dados/catalogo.json",
    "sapl": ROOT / "dados/sapl.json",
    "legisla": ROOT / "dados/legisla.json",
    "doe": ROOT / "dados/doe.json",
}
SNAPSHOT = ROOT / "dados/controle-coleta.json"
ALERTS = ROOT / "dados/alertas.json"
STATUS = ROOT / "dados/situacao-juridica.json"

# Triagem de assuntos potencialmente relevantes à Procuradoria. Não é classificação jurídica.
PGE_TERMS = {
    "Organização e atuação da PGE": re.compile(r"procuradoria.?geral do estado|procurador(?:a)? do estado|consultoria jurídica|representação judicial", re.I),
    "Pessoal e regime jurídico": re.compile(r"servidor público|regime jurídico|plano de cargos|remuneração|previdência|aposentadoria", re.I),
    "Administração e contratos": re.compile(r"licitaç|contrato administrativo|organização administrativa|processo administrativo|controle interno", re.I),
    "Orçamento e finanças": re.compile(r"orçamento|crédito adicional|dívida pública|receita tributária|tribut|fiscal", re.I),
    "Patrimônio e bens públicos": re.compile(r"patrimônio público|bens do estado|desapropria|alienação de bens", re.I),
    "Políticas públicas e direitos": re.compile(r"saúde pública|educação|segurança pública|meio ambiente|direitos humanos", re.I),
}

def read_json(path, default):
    try:
        if not path.exists() or path.stat().st_size == 0:
            return default
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default

def all_records():
    records = {}
    for name, path in FILES.items():
        raw = read_json(path, [])
        items = raw.get("itens", []) if name == "doe" and isinstance(raw, dict) else raw
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and item.get("id"):
                records[str(item["id"])] = item
    return records

def main():
    records = all_records()
    previous = read_json(SNAPSHOT, {"ids": []})
    previous_ids = set(map(str, previous.get("ids", [])))
    first_run = not bool(previous_ids)
    new_items = [] if first_run else [x for key, x in records.items() if key not in previous_ids]
    new_items.sort(key=lambda x: (x.get("d", ""), x.get("t", "")), reverse=True)

    alerts = []
    seen_alert_keys = set()
    for item in new_items:
        alert_key = (str(item.get("tp", "")), re.sub("[^0-9]", "", str(item.get("n", ""))), str(item.get("a", "")))
        if alert_key in seen_alert_keys:
            continue
        seen_alert_keys.add(alert_key)
        text = " ".join(str(item.get(k, "")) for k in ("t", "e"))
        subjects = [label for label, pattern in PGE_TERMS.items() if pattern.search(text)]
        alerts.append({
            "id": item["id"], "titulo": item.get("t", "Ato sem título"),
            "data": item.get("d"), "tipo": item.get("tp"),
            "url": item.get("url"), "fonte": item.get("fonte"),
            "interesse_pge": bool(subjects), "assuntos_pge": subjects,
            "status_juridico": "nao_verificada",
            "observacao": "Nova publicação detectada. Conferir o ato oficial e seus efeitos jurídicos."
        })

    ALERTS.write_text(json.dumps({
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "primeira_execucao": first_run,
        "total_novas_publicacoes": len(alerts),
        "itens": alerts
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # A situação só é exibida como confirmada quando há registro humano com evidência.
    curated = read_json(STATUS, {"schema": 1, "descricao": "Registros revisados por pessoa responsável.", "normas": {}})
    if not isinstance(curated, dict) or not isinstance(curated.get("normas"), dict):
        raise ValueError("dados/situacao-juridica.json deve conter o objeto 'normas'.")
    allowed = {"vigente", "revogada_total", "revogada_parcial", "eficacia_exaurida", "em_analise"}
    for norm_id, entry in curated["normas"].items():
        if not isinstance(entry, dict) or entry.get("situacao") not in allowed:
            raise ValueError(f"Situação jurídica inválida para {norm_id}.")
        if entry.get("situacao") != "em_analise":
            evidence = str(entry.get("evidencia", ""))
            if not evidence.startswith("https://"):
                raise ValueError(f"Situação de {norm_id} exige URL HTTPS de evidência oficial.")
            if not entry.get("conferido_em") or not entry.get("ato_verificador"):
                raise ValueError(f"Situação de {norm_id} exige data de conferência e identificação do ato verificador.")
            if entry.get("situacao") == "revogada_parcial" and not entry.get("dispositivos_afetados"):
                raise ValueError(f"Revogação parcial de {norm_id} exige a lista de dispositivos afetados.")
    SNAPSHOT.write_text(json.dumps({
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ids": sorted(records.keys())
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Normas únicas: {len(records)} | novas publicações: {len(alerts)} | primeira execução: {first_run}")

if __name__ == "__main__":
    main()
