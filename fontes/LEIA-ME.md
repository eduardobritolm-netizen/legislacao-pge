# Fontes dos textos compilados

Cada arquivo em `rhnet/` é o texto consolidado copiado do RHNET/SEAD (https://rhnet.lunix.com.br/legislacao-estadual/), com as "Notas Remissivas".

Para compilar uma nova norma:
1. Copie o texto da norma no RHNET e salve aqui como `rhnet/<sigla><número>-<ano>.txt` (ex.: `ld123-2019.txt`).
2. Ao salvar, o GitHub roda `scripts/compilar.py` e gera `textos/compilados/<mesmo nome>.html`.
3. Inclua a norma em `dados/catalogo.json` com `"txt": "textos/compilados/<nome>.html"` e `"compilado": 1`.

Erros do RHNET e alterações que ele ainda não registrou ficam na função de ajustes da norma, no fim de `scripts/compilar.py`.
