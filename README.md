# Legislação compilada da PGE-AM (protótipo)

Site estático: roda no GitHub Pages, sem servidor.

## Publicar
1. Crie um repositório (ex.: `legislacao-pge`) e envie todos estes arquivos.
2. Settings → Pages → Source: *Deploy from a branch* → `main` / `(root)` → Save.
3. Em 1–2 minutos o site fica em `https://SEU-USUARIO.github.io/legislacao-pge/`.

## Alimentar
Tudo se edita pelo próprio site do GitHub (ícone de lápis), sem programar.

**Nova norma no catálogo** – `dados/catalogo.json`, acrescente:
```json
{"id":"lc4","tp":"LC","t":"LEI COMPLEMENTAR N.º 4, DE ...","e":"Ementa...","d":"1991-03-08"}
```
Tipos (`tp`): `LD`, `LC`, `L`, `D`, `R`, `P`. Data no formato AAAA-MM-DD.
Para texto compilado, inclua `"comp":1` e crie `dados/normas/<id>.json`.

**Texto compilado** – `dados/normas/<id>.json`:
- `versoes`: cada norma que altera a lei (`d` = início da vigência, `t` = nome). `orig` é o texto original.
- `dispositivos`: na ordem da lei. `{"h":"CAPÍTULO ..."}` é título; cada dispositivo tem `v` (lista de redações):
  - redação: `{"n":"orig","x":"<b>Art. 1.º</b> texto"}`
  - nova redação: acrescente `{"n":"l6105","x":"<b>Art. 1.º</b> novo texto"}` — a antiga aparece riscada com "(Redação dada pela ...)"
  - revogação: `{"n":"l6105","rev":1}`
  - dispositivo incluído: a primeira redação já vem com a norma alteradora (ex.: `"n":"l6225"`)
  - parágrafo/inciso recuado: `"i":1`
  - quadro do anexo: `{"n":"orig","tb":"Título","r":[["01","Cargo","AD-1"]]}`

Cada alteração fica no histórico de commits do GitHub (quem mudou, quando, o quê).

> Atenção: a redação da LD 123/2019 neste protótipo é ilustrativa. Substitua pelo texto oficial do DOE.
