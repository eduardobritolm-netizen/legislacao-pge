# Plano preliminar de arquitetura e hospedagem — Portal da Legislação PGE-AM

**Status:** proposta técnica para validação com a área de Tecnologia da Informação da PGE-AM.  
**Objetivo:** evoluir o protótipo estático hospedado no GitHub Pages para uma plataforma institucional de consolidação e inteligência legislativa, mantendo o GitHub como repositório de código, se autorizado, e transferindo a execução de produção para ambiente aprovado pela PGE-AM.

## 1. Diretriz do projeto

O Portal da Legislação PGE-AM deverá ser o ambiente de consulta, consolidação e acompanhamento da legislação estadual. O Legisla.AM, o Diário Oficial, o SAPL/ALEAM e outras bases oficiais serão tratados como fontes de dados, não como substitutos do portal institucional.

A plataforma deverá distinguir claramente:
- texto original publicado oficialmente;
- alterações identificadas automaticamente;
- texto consolidado gerado pelo sistema;
- texto consolidado revisado e validado juridicamente;
- situação de vigência ainda não verificada.

A automação não poderá presumir vigência, revogação tácita, repristinação ou efeitos temporais sem evidência e revisão apropriadas.

## 2. Arquitetura-alvo recomendada

### Camada pública
- Aplicação acessível pela internet em subdomínio institucional definido pela PGE-AM.
- HTTPS obrigatório, certificado gerenciado institucionalmente e cabeçalhos de segurança.
- Páginas públicas sem autenticação para consulta de normas e textos consolidados.
- URLs permanentes por norma e, quando possível, por dispositivo.
- Sitemap XML, robots.txt, metadados, dados estruturados e páginas renderizadas/indexáveis por mecanismos de busca.
- A área administrativa não deve ser indexada e deverá exigir autenticação institucional.

### Aplicação e serviços
- Aplicação web com interface de pesquisa, ficha normativa, histórico, comparação de redações e alertas.
- API para consulta do catálogo, versões, dispositivos, fontes e situação jurídica.
- Banco de dados relacional PostgreSQL para normas, versões, relações de alteração, evidências, usuários e auditoria.
- Serviço de coleta agendada, independente da interface pública.
- Fila ou mecanismo de tarefas para coleta, extração, comparação e reprocessamento.
- Painel administrativo para revisão jurídica, correção de metadados e publicação de consolidações.

### Infraestrutura
Preferência inicial: máquina virtual ou ambiente de containers gerenciado pela PGE-AM, em segmento de rede adequado à publicação de serviço público, com proxy reverso/WAF institucional na borda. A topologia definitiva depende da arquitetura e das políticas de segurança da PGE.

Componentes de referência:
- Linux suportado institucionalmente;
- Docker/Podman ou implantação convencional, conforme padrão da TI;
- Nginx ou proxy reverso institucional;
- aplicação e API;
- PostgreSQL;
- trabalhador de coleta e processamento;
- armazenamento de backups e documentos;
- monitoramento de disponibilidade, erros, espaço e execução das rotinas.

Não se recomenda expor banco de dados, painel administrativo, SSH ou serviços internos diretamente à internet.

## 3. Alternativas de hospedagem a avaliar com a TI

| Alternativa | Vantagens | Pontos a validar |
|---|---|---|
| VM no datacenter da PGE-AM | Controle institucional, integração com rede, DNS e políticas internas | Capacidade, redundância, DMZ, backup, equipe de operação e acesso externo |
| Plataforma de containers institucional | Padronização, isolamento, escalabilidade e implantação reproduzível | Existência de Kubernetes/OpenShift ou serviço equivalente, registry e operação |
| Nuvem contratada pelo Estado | Elasticidade, disponibilidade e expansão | Contrato vigente, região, soberania/localização dos dados, custos, segurança e integração |
| Hospedagem estática institucional | Baixo custo e operação simples para páginas públicas | Não atende sozinha ao motor de consolidação, API, banco e área administrativa |

**Recomendação preliminar:** priorizar VM institucional ou containers gerenciados pela TI, com publicação por proxy reverso/WAF. A escolha deve seguir os padrões já adotados pela PGE-AM e pelo Estado, evitando criar uma infraestrutura paralela sem suporte operacional.

## 4. Requisitos mínimos para dimensionamento

A TI deverá informar ou validar:
1. existência de ambiente de homologação e produção;
2. disponibilidade de VM, containers ou nuvem institucional;
3. sistema operacional e versões suportadas;
4. CPU, memória, armazenamento e possibilidade de expansão;
5. PostgreSQL institucional ou autorização para instância dedicada;
6. DNS/subdomínio institucional e emissão/renovação de certificado TLS;
7. proxy reverso, WAF, firewall e publicação na internet;
8. política de backup, retenção e teste de restauração;
9. monitoramento, logs, resposta a incidentes e disponibilidade esperada;
10. autenticação institucional (SSO/AD/LDAP) para equipe administrativa;
11. política para repositório Git, CI/CD e eventual runner interno;
12. regras de acesso de saída à internet para consultar fontes oficiais;
13. responsável técnico e fluxo de mudanças em produção.

## 5. Fluxo de consolidação legislativa

1. Coletar novos atos nas fontes oficiais, preservando URL, identificador, data de publicação e cópia do conteúdo obtido.
2. Normalizar metadados e identificar possíveis duplicidades.
3. Extrair referências a normas e dispositivos alterados.
4. Relacionar norma alteradora, norma alterada e dispositivos afetados.
5. Produzir proposta de nova redação consolidada e comparação com a versão anterior.
6. Registrar fonte, data de coleta, algoritmo/versão do processamento e evidências.
7. Encaminhar alterações relevantes para fila de revisão.
8. Publicar como **consolidado revisado** somente após validação por responsável autorizado; antes disso, identificar claramente como conteúdo automatizado ou pendente de conferência.
9. Manter todas as versões anteriores e trilha de auditoria.

## 6. Segurança, continuidade e governança

- Separar aplicação pública, API, banco de dados e administração por rede e permissões.
- Aplicar menor privilégio, autenticação forte e perfis de acesso.
- Manter segredos fora do repositório e dos arquivos públicos.
- Criptografar tráfego em trânsito e proteger backups.
- Registrar operações administrativas e alterações em consolidações.
- Fazer backup periódico e testar restauração.
- Manter ambientes separados de desenvolvimento, homologação e produção.
- Realizar análise de dependências, atualização de componentes e correções de segurança.
- Não armazenar dados pessoais desnecessários; observar políticas institucionais e a LGPD quando aplicável.

## 7. Migração em etapas

**Etapa 1 — diagnóstico e desenho:** validar infraestrutura, requisitos de segurança, domínio, operação e responsáveis com a TI.

**Etapa 2 — separar o protótipo em componentes:** desacoplar interface, coleta, validação e dados; criar modelo relacional para normas, versões, dispositivos, fontes e relações de alteração.

**Etapa 3 — motor de consolidação:** implementar histórico de versões, comparação de redações, relações entre atos e fluxo de revisão jurídica.

**Etapa 4 — homologação:** importar catálogo atual, testar coleta, integridade, segurança, acessibilidade, desempenho e indexação.

**Etapa 5 — produção:** publicar no ambiente institucional, configurar monitoramento, backups, DNS, TLS e rotina operacional.

**Etapa 6 — evolução:** ampliar cobertura histórica, incluir atos infralegais, alertas temáticos e consultas por dispositivo e data de referência.

## 8. Situação atual do protótipo

O projeto atual é um site estático publicado no GitHub Pages. A coleta diária é executada pelo GitHub Actions e os scripts gravam os resultados em arquivos JSON versionados no repositório. Essa solução é útil para prototipagem, transparência do histórico e validação inicial, mas não deve ser presumida como arquitetura definitiva de produção institucional.

A migração exigirá, entre outros pontos:
- substituir a dependência operacional do GitHub Actions por agendador/worker aprovado pela PGE ou integração CI/CD institucional;
- deixar de usar commits no repositório como mecanismo primário de persistência dos dados de produção;
- migrar catálogo e histórico para banco de dados;
- criar API e camada administrativa;
- implementar renderização pública indexável, inclusive para páginas individuais de normas;
- preservar o repositório Git como histórico de código e, se conveniente, de esquemas e regras de transformação.

## 9. Decisões pendentes da TI

Este documento não presume que a PGE-AM já disponha de VM, cluster, banco de dados, WAF, DNS ou capacidade operacional disponíveis. Essas informações precisam ser confirmadas antes do dimensionamento e da escolha da hospedagem.

**Resultado esperado:** ambiente institucional sustentável, com portal público indexável, atualização automatizada, trilha de auditoria e consolidação legislativa rastreável e sujeita à validação jurídica.
