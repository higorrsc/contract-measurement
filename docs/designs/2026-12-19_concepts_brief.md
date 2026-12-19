# Modernização da UI (Fase 2) — React, Tailwind CSS e shadcn/ui

* **Author:** Higor Rodrigues dos Santos Cruz
* **Date:** 2026-12-19

## Overview

Evolução da camada de interface do frontend (`frontend/`, Next.js 16 / React 19) substituindo o HTML puro e o CSS básico atual por componentes React reutilizáveis estilizados com Tailwind CSS e `shadcn/ui`. A mudança é restrita à interface (sem alterações de contrato no backend ou no BFF), adicionando responsividade para mobile, tablet e desktop, feedback visual (skeletons e toasts), cards/barras de consumo contratual, árvore visual de centros de custo, separação das telas administrativas e cobertura de testes de componente e E2E.

## Analysis

### Diagnóstico da Base Atual

* `frontend/package.json` possui apenas `next` (`^16.0.0`), `react` (`^19.0.0`), `react-dom` (`^19.0.0`), `typescript` e `openapi-typescript`. Não há Tailwind CSS, `shadcn/ui`, biblioteca de ícones ou ferramentas de teste configuradas.
* `src/lib/api/schema.d.ts` e `src/lib/api/client.ts` já retornam valores monetários e percentuais como strings decimais, além de `CostCenterResponse` e `CostCenterRollupResponse` com `parent_id`, `path`, `code`, `name` e `is_active` — o que permite montar a árvore de centros de custo no cliente sem alterar a API.
* `src/lib/api/schema.d.ts` já possui endpoints `PATCH` (fornecedores, centros de custo, contratos) e `POST /api/v1/cost-centers/{cost_center_id}/reparent` que ainda não estão expostos em `client.ts`.
* `admin/page.tsx` concentra os 3 cadastros (fornecedores, centros de custo e contratos) em uma única página, sem listagens dedicadas.
* `AppShell.tsx` não adapta a navegação ao `user.role` (`OPERATOR`, `APPROVER`, `ADMIN`).

### Contradições Inventivas e Padrões Aplicados

1. **Profundidade da árvore de centros de custo vs. largura mobile (360px):**
   * *Padrão (Segmentação + Divulgação Aninhada):* Em telas grandes (`lg+`), renderizar uma Tree-Table expansível com colunas financeiras alinhadas (`tabular-nums`). Em mobile e tablet, alternar para lista/accordion com indentação limitada e chips de `path` para evitar overflow horizontal.
2. **Exclusão de linhas de serviço na Fase 2 vs. extensibilidade para a Fase 3:**
   * *Padrão (Ação Preliminar + Composição por Slots):* `BulletinForm` e `ContractSummary` devem aceitar slots opcionais (ex.: `lineItemsSlot`) e view-models desacoplados dos DTOs brutos de `schema.d.ts`, permitindo acoplar linhas de serviço depois sem reescrever o layout das páginas.
3. **Testes de componente isolados vs. confiabilidade no ambiente real:**
   * *Padrão (Amortecimento Prévio):* Tipar todos os mocks/fixtures dos testes de componente diretamente contra `schema.d.ts` (Vitest + React Testing Library) e usar Playwright para fluxos ponta a ponta entre perfis (`ADMIN`, `OPERATOR`, `APPROVER`) contra o backend/BFF reais.

### Trade-offs Secundários

* **Peso de dependências e CI:** Adicionar Tailwind, `shadcn/ui`, Vitest e Playwright aumenta o tempo de instalação e build no CI.

* **Mais cliques na administração:** Separar `/admin` em sub-rotas (`/admin/suppliers`, `/admin/cost-centers`, `/admin/contracts`) adiciona troca de rota ao cadastrar em sequência, mitigado por sub-navegação persistente em `admin/layout.tsx` e redirecionamento de `/admin`.
* **Montagem da árvore no cliente:** Funciona com o retorno atual não paginado de `listCostCenters()` / `listCostCenterRollups()`; se a API passar a paginar no futuro, exigirá carregamento sob demanda.
* **Precisão decimal:** Manter strings decimais para cálculos/payloads e converter para `Number` apenas para largura visual das barras de progresso (limitada entre `0` e `100`).

### Ideal Final Result (IFR)

Uma interface responsiva em Next.js 16 + Tailwind CSS + `shadcn/ui` cobrindo `/login`, `/contracts`, `/bulletins`, `/approvals` e `/admin/*`, sem alterações no backend/BFF, com skeletons, toasts, cards de consumo distinguindo saldo consumido/reservado/disponível, árvore responsiva de centros de custo, componentes extensíveis para a Fase 3 e validação automatizada via Vitest e Playwright.

## Goals vs. Non-Goals

* **In-Scope Goals:**
  * Configurar Tailwind CSS e `shadcn/ui` no `frontend/` compatíveis com React 19 e Next.js 16.
  * Criar biblioteca de componentes reutilizáveis (`src/components/ui/*` para primitivos e `src/components/<domínio>/*` para módulos de negócio) substituindo o HTML puro em `AppShell`, `login`, `contracts`, `bulletins`, `approvals` e `admin`.
  * Garantir responsividade em mobile, tablet e desktop (incluindo conversão de tabelas financeiras largas para cards/listas no mobile).
  * Adicionar skeletons de carregamento, toasts de feedback para mutações e cards/barras de progresso de consumo contratual (valor total, saldo consumido, saldo reservado, saldo disponível e % de consumo).
  * Separar `/admin` em rotas independentes (`/admin/suppliers`, `/admin/cost-centers`, `/admin/contracts`) preservando compatibilidade da rota `/admin`, com listagens, criação e conexão aos endpoints `PATCH` (edição/desativação) e `reparent` já definidos em `schema.d.ts` via `src/lib/api/client.ts`.
  * Implementar visualização em árvore hierárquica dos centros de custo (Tree-Table no desktop e lista/accordion com indentação limitada e chips de `path` no mobile/tablet).
  * Configurar e escrever testes de componente (mockados, tipados com `schema.d.ts`) e testes E2E (Playwright contra backend/BFF reais usando arquivo de seed e SQLite em memória).

* **Out-of-Scope Non-Goals:**
  * Alterações de schema, endpoints ou regras de negócio no backend FastAPI ou no BFF.
  * Cadastro detalhado de contratos com linhas de serviço e seleção de linhas de serviço nos boletins (postergado para fase futura).
  * Paginação server-side na árvore de centros de custo.

## Alternatives Weighed

* **Manter `/admin` em página única com abas em vez de rotas separadas:** Rejeitado pelo autor, que definiu a separação em rotas e telas independentes para os 3 cadastros administrativos.
* **Testar apenas com mocks ou apenas com E2E:** Rejeitado pelo autor, que optou por manter os dois níveis (componente mockado + E2E real).
* **Apenas adicionar `overflow-x-auto` em tabelas HTML para mobile:** Rejeitado na análise de design por gerar má usabilidade em telas de 360px em fluxos de aprovação e medição; substituído por layout em cards no mobile.

## Key Decisions & Staging for Next Steps

* A Fase 2 é estritamente de UI e wiring de endpoints já existentes no OpenAPI; nenhum contrato de API/BFF será modificado.
* As rotas `/admin/suppliers`, `/admin/cost-centers` e `/admin/contracts` serão independentes e conectarão criação, listagem, `PATCH` (edição/desativação) e `reparent` já existentes em `schema.d.ts`.
* Tabelas financeiras largas serão convertidas em cards no mobile; a árvore de centros de custo usará indentação limitada + chips de `path` em telas pequenas.
* Testes E2E em Playwright rodarão contra o backend/BFF reais utilizando um arquivo de seed dedicado sobre SQLite em memória.
* Componentes de contrato e boletim serão desenhados com slots/view-models desacoplados para receber linhas de serviço na Fase 3.
