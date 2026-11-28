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


## Atualização e integridade das bases

O workflow `.github/workflows/atualizar.yml` executa a coleta diariamente às 09:17 UTC (05:17 em Manaus) e também pode ser iniciado manualmente em **Actions → Atualizar legislação (DOE, Legisla e SAPL) → Run workflow**.

Após a coleta, `scripts/validar_dados.py` verifica a estrutura das três bases, contabiliza registros incompletos e identificadores repetidos e gera `dados/status.json`. O portal usa esse arquivo para exibir a data da última validação, o volume de registros e a data de publicação mais recente identificada em cada fonte.

**Importante:** validação estrutural não equivale a validação jurídica. A automação não declara, por si só, que uma norma está vigente, revogada ou integralmente consolidada. Essas classificações exigem identificação confiável dos atos alteradores, regras de vigência e conferência editorial/jurídica. Os links para as publicações oficiais devem ser preservados.

## Próximas etapas recomendadas

1. Criar relações explícitas entre norma alteradora e norma alterada.
2. Registrar vigência, revogação total/parcial e dispositivos afetados, com referência à publicação oficial.
3. Exibir histórico de versões e comparação entre redações.
4. Implementar alertas de novas normas e alterações, inicialmente por relatório de execução e notificações do GitHub.
5. Adotar revisão humana antes de publicar consolidações jurídicas como texto vigente.
