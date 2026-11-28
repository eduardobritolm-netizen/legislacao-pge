"""Valida os arquivos de catálogo e gera um painel de integridade da coleta."""
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "SAPL/ALEAM": ("dados/sapl.json", "array"),
    "Legisla.AM": ("dados/legisla.json", "array"),
    "Diário Oficial": ("dados/doe.json", "items"),
}

def load(path):
    with (ROOT / path).open(encoding="utf-8") as f:
        return json.load(f)

def inspect(label, path, mode):
    raw = load(path)
    records = raw.get("itens", []) if mode == "items" else raw
    if not isinstance(records, list):
        raise ValueError(f"{label}: estrutura de dados não é uma lista")
    ids = [str(x.get("id", "")) for x in records if isinstance(x, dict)]
    duplicates = sorted(k for k, n in Counter(ids).items() if k and n > 1)
    incomplete = sum(
        1 for x in records
        if not isinstance(x, dict) or not all(x.get(k) for k in ("id", "tp", "t", "d"))
    )
    dates = [x.get("d") for x in records if isinstance(x, dict) and isinstance(x.get("d"), str)]
    valid_dates = [d for d in dates if len(d) == 10 and d[4:5] == "-" and d[7:8] == "-"]
    return {
        "arquivo": path,
        "registros": len(records),
        "publicacao_mais_recente": max(valid_dates, default=None),
        "ids_duplicados": len(duplicates),
        "registros_incompletos": incomplete,
        "avisos": (["Há identificadores duplicados."] if duplicates else [])
                  + ([f"{incomplete} registros sem campos essenciais."] if incomplete else []),
    }

def main():
    report = {
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fuso": "UTC",
        "fontes": {},
        "situacao": "ok",
    }
    for label, (path, mode) in SOURCES.items():
        report["fontes"][label] = inspect(label, path, mode)
    warnings = [w for item in report["fontes"].values() for w in item["avisos"]]
    if warnings:
        report["situacao"] = "atencao"
    (ROOT / "dados/status.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for label, item in report["fontes"].items():
        print(f"{label}: {item['registros']} registros; duplicados={item['ids_duplicados']}; incompletos={item['registros_incompletos']}")
    print("Situação da validação:", report["situacao"])

if __name__ == "__main__":
    main()
