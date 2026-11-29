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

## Inteligência legislativa: vigência, alertas e área PGE

### Cobertura das fontes

- **SAPL/ALEAM:** a coleta consulta registros desde 1852, conforme a disponibilidade e a indexação histórica efetivamente existentes no SAPL.
  - A coleta identifica o tipo oficial `9` como **Lei Delegada (LD)** e gera também a base temática independente `dados/leis-delegadas-sapl.json`, além de manter essas normas na base geral `dados/sapl.json` e no catálogo integrado.
- **Legisla.AM:** a coleta percorre o acervo a partir de 2019.
- **Diário Oficial:** a coleta é incremental e parte do identificador de edição já registrado em `dados/doe.json`; a cobertura histórica depende do ponto inicial e da disponibilidade do serviço.
- A cobertura integral é uma meta de catalogação, não uma garantia já alcançada. Podem existir lacunas, duplicidades e registros sem texto integral.

### Situação jurídica

`dados/situacao-juridica.json` é um cadastro editorial de revisão humana. Situações aceitas: `vigente`, `revogada_total`, `revogada_parcial`, `eficacia_exaurida` e `em_analise`. Para classificar uma norma como vigente, revogada ou com eficácia exaurida, registre URL HTTPS de evidência oficial, `conferido_em` e `ato_verificador`. Para revogação parcial, informe também `dispositivos_afetados`. Não preencha automaticamente a situação como vigente: ausência de revogação localizada não prova vigência.

### Alertas e triagem PGE

`scripts/gerar_inteligencia.py` compara os identificadores com `dados/controle-coleta.json` e gera `dados/alertas.json`. A primeira execução estabelece a linha de base; as seguintes identificam novos registros. A área `#pge` usa termos de título e ementa para apontar normas potencialmente relevantes, sem substituir análise jurídica.

O portal oferece `#alertas`, `#pge` e indicação explícita de situação não verificada nas fichas. A rotina não interpreta automaticamente revogação tácita, repristinação, eficácia temporal ou decisões judiciais. A classificação final exige revisão jurídica e referência ao ato oficial.


## Relações legislativas e histórico de alterações

O script `scripts/gerar_relacionamentos.py` examina títulos, ementas e textos integrais disponíveis para localizar referências normativas explícitas associadas a verbos como alterar, acrescentar, incluir e revogar. O resultado é gravado em `dados/relacionamentos.json` e atualizado diariamente após a coleta.

Cada relação contém norma de origem, norma referenciada, tipo de relação, trecho textual de evidência, fonte e indicação de que ainda não passou por revisão humana. Referências ambíguas ou não localizadas ficam em `referencias_pendentes`, sem associação forçada.

**Limites jurídicos:** a detecção é textual e automatizada. Não identifica com segurança revogação tácita, repristinação, efeitos temporais, vacatio legis, inconstitucionalidade ou alcance de decisões judiciais. Uma menção a outra lei não basta para provar alteração. A relação deve ser conferida no texto oficial, inclusive quanto aos artigos e parágrafos atingidos. A rotina não altera `dados/situacao-juridica.json` e nunca converte automaticamente uma norma em vigente ou revogada.

## Console administrativo da situação jurídica

A rota `#admin` disponibiliza a ficha editorial para revisão manual de cada norma. Permite localizar registros, classificar a situação jurídica, informar data de conferência, fundamento, evidência oficial, ato verificador e dispositivos afetados.

**Fluxo de publicação no protótipo estático:** faça as revisões na tela Administração, exporte o arquivo `situacao-juridica.json` e substitua o arquivo homônimo em `dados/` no repositório. O arquivo exportado deve ser revisado antes do commit. A tela não autentica usuários e não grava diretamente no GitHub; a rota não deve ser tratada como área privada ou segura enquanto o portal permanecer no GitHub Pages.

Os filtros da consulta pública permitem selecionar período/ano, tipo, situação jurídica, ordenação e volume de 100, 500 ou todas as normas. A opção “todas” mostra todos os registros carregados no catálogo integrado naquele momento; não significa que a cobertura histórica esteja completa.
