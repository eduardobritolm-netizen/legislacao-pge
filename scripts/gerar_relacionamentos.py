"""Identifica relações legislativas expressamente indicadas nos títulos/ementas/textos.

A rotina não presume revogação tácita nem conclui vigência. Só registra relações
quando há verbo de alteração/revogação e referência normativa explícita resolvida
de forma unívoca no catálogo. Toda relação aponta a evidência textual e a fonte.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOGO = ROOT / "dados/catalogo.json"
OUT = ROOT / "dados/relacionamentos.json"
TEXTOS = ROOT

TIPOS = {
    "lei complementar": "LC", "lei delegada": "LD", "lei promulgada": "LPR",
    "emenda constitucional": "EC", "decreto legislativo": "DL",
    "resolução legislativa": "RL", "resolucao legislativa": "RL",
    "lei": "L", "decreto": "D",
}
ACAO = re.compile(r"\b(altera|alteram|alterando|dá nova redação|da nova redacao|acrescenta|inclui|insere|revoga|revogam|revogando|revogação|revogacao|modifica|modificam|altera\s+dispositivo)\b", re.I)
REF = re.compile(
    r"\b(Lei\s+Complementar|Lei\s+Delegada|Lei\s+Promulgada|Emenda\s+Constitucional|Decreto\s+Legislativo|Resolução\s+Legislativa|Resolucao\s+Legislativa|Lei|Decreto)\s+(?:n[ºo°.]?\s*)?(\d[\d.]*)"
    r"(?:\s*,?\s*de\s+\d{1,2}\s+de\s+[A-Za-zÀ-ÿ]+\s+de\s+(\d{4}))?",
    re.I,
)

def load(path, default):
    if not path.exists() or not path.stat().st_size:
        return default
    return json.loads(path.read_text(encoding="utf-8"))

def norm_num(value):
    return re.sub(r"\D", "", str(value or ""))

def main():
    catalogo = load(CATALOGO, [])
    by_key = {}
    for item in catalogo:
        tp, num = str(item.get("tp", "")).upper(), norm_num(item.get("n"))
        if tp and num:
            by_key.setdefault((tp, num), []).append(item)

    relations, unresolved = [], []
    seen = set()
    for source in catalogo:
        source_id = source.get("id")
        if not source_id:
            continue
        chunks = [str(source.get("t", "")), str(source.get("e", ""))]
        text_path = source.get("txt")
        if text_path:
            p = ROOT / text_path
            if p.exists():
                chunks.append(p.read_text(encoding="utf-8", errors="replace"))
        text = "\n".join(chunks)
        for match in REF.finditer(text):
            prefix = text[max(0, match.start()-180):match.start()]
            suffix = text[match.end():min(len(text), match.end()+100)]
            action = ACAO.search(prefix[-180:] + " " + suffix[:100])
            if not action:
                continue
            type_name, number, year = match.groups()
            tp = TIPOS.get(type_name.lower())
            if not tp:
                continue
            candidates = by_key.get((tp, norm_num(number)), [])
            if year:
                candidates = [x for x in candidates if str(x.get("a", "")) == year]
            candidates = [x for x in candidates if x.get("id") != source_id]
            if len(candidates) != 1:
                unresolved.append({
                    "norma_origem": source_id, "referencia": match.group(0),
                    "motivo": "referência não resolvida de forma unívoca",
                    "candidatos": [x.get("id") for x in candidates]
                })
                continue
            target = candidates[0]
            around = text[max(0, match.start()-180):min(len(text), match.end()+100)]
            action_text = action.group(0).lower()
            if "revog" in action_text:
                kind = "revoga"
            elif "acrescent" in action_text or "inclui" in action_text or "insere" in action_text:
                kind = "acrescenta_dispositivo"
            elif "redação" in action_text or "redacao" in action_text:
                kind = "nova_redacao"
            else:
                kind = "altera"
            key = (source_id, target["id"], kind)
            if key in seen:
                continue
            seen.add(key)
            relations.append({
                "id": f"{source_id}__{kind}__{target['id']}",
                "norma_origem": source_id,
                "norma_destino": target["id"],
                "relacao": kind,
                "referencia_detectada": match.group(0),
                "trecho_evidencia": re.sub(r"\s+", " ", around).strip()[:500],
                "fonte_evidencia": source.get("url") or source.get("doe") or source.get("legisla") or source.get("urlsapl") or "",
                "data_origem": source.get("d", ""),
                "revisao_humana": False,
                "observacao": "Relação textual automatizada; confirmar o dispositivo e o alcance jurídico antes de usar como conclusão."
            })

    relations.sort(key=lambda x: (x["data_origem"], x["norma_origem"]), reverse=True)
    OUT.write_text(json.dumps({
        "schema": 1,
        "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "metodo": "referências normativas explícitas associadas a verbos de alteração, inclusão ou revogação",
        "total_relacoes": len(relations),
        "total_referencias_nao_resolvidas": len(unresolved),
        "relacoes": relations,
        "referencias_pendentes": unresolved
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Relações explícitas: {len(relations)} | referências pendentes: {len(unresolved)}")

if __name__ == "__main__":
    main()
