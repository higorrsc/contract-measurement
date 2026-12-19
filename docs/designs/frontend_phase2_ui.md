# Modernização da UI (Fase 2) — React, Tailwind CSS, shadcn/ui e Testes

* **Author:** Higor Rodrigues dos Santos Cruz
* **Status:** In Review
* **Date:** 2026-12-19

--------------------------------------------------------------------------------

## Overview

Este documento define o design da Fase 2 do frontend (`frontend/`, Next.js 16 / React 19) da plataforma de medição de contratos. O objetivo é substituir a interface atual baseada em marcação JSX com elementos HTML nativos e CSS básico (`globals.css`) por uma arquitetura de componentes React reutilizáveis estilizados com Tailwind CSS v4 e `shadcn/ui`, mantendo intactos os contratos atuais do backend FastAPI e do BFF (Backend for Frontend) Next.js.

A entrega inclui responsividade nos breakpoints alvo (`<768px` mobile, `md+` / `<1024px` tablet e `lg+` desktop), feedback de carregamento e ações (skeletons e toasts), cards/barras de consumo contratual, árvore visual de centros de custo, separação da página única `/admin` em rotas dedicadas conectadas aos endpoints já existentes em `src/lib/api/schema.d.ts`, além de uma suíte de testes de componente (mockados) e E2E (Playwright contra o backend/BFF reais utilizando um banco PostgreSQL dedicado de testes no `compose.yml` com script idempotente de seed/reset).

## The Problem

A interface da Fase 1 cumpre o fluxo básico, mas apresenta limitações estruturais e de usabilidade:

1. **Acoplamento a elementos HTML nativos e CSS global:** páginas como `bulletins/page.tsx` (328 linhas) e `admin/page.tsx` (238 linhas) misturam estado, chamadas de API e marcação JSX inline sem primitivos de UI compartilhados, dificultando manutenção e consistência visual.
2. **Sobrecarga em `/admin` e ausência de gestão pós-criação:** os três cadastros (fornecedores, centros de custo e contratos) dividem a mesma tela sem listagens dedicadas nem UI conectada aos endpoints `PATCH` e `reparent` já disponíveis no schema OpenAPI.
3. **Baixa visibilidade financeira e hierárquica:** a tela de contratos exibe tabelas planas sem resumo visual do consumo contratual (valor total, consumido, reservado, disponível) e sem representação em árvore da hierarquia de centros de custo (`parent_id` / `path`).
4. **Ausência de responsividade e feedback assíncrono:** tabelas financeiras largas não se adaptam a telas mobile/tablet, não há skeletons durante o carregamento inicial nem notificações toast para ações de mutação.
5. **Ausência de testes automatizados no frontend:** `frontend/package.json` não possui nenhuma infraestrutura de testes de componente ou E2E para prevenir regressões.

## Goals

* **Base de UI padronizada:** Inicializar Tailwind CSS v4 e `shadcn/ui` via CLI (`npx shadcn@latest init` / `add`) compatíveis com Next.js 16 e React 19, organizando primitivos em `src/components/ui/*` e componentes de domínio em `src/components/<domínio>/*`.
* **Responsividade multi-dispositivo:** Adaptar `AppShell` e todas as páginas (`/login`, `/contracts`, `/bulletins`, `/approvals`, `/admin/*`) para os breakpoints `<768px`, `md+` e `lg+`, convertendo tabelas com ações densas em cards empilhados no mobile.
* **Feedback assíncrono e leitura financeira com dados existentes:** Adicionar `Skeleton` no carregamento inicial, `toast` (`sonner`) para feedback de mutações e cards/barras de progresso de consumo contratual diferenciando saldo consumido (medições concluídas), reservado (boletins submetidos/aprovados em andamento) e disponível.
* **Árvore visual de centros de custo:** Renderizar a hierarquia de centros de custo no cliente a partir de `CostCenterResponse` / `CostCenterRollupResponse`, com Tree-Table expansível em `lg+` e lista/accordion com indentação limitada e chips de `path` em `<1024px`.
* **Separação e completude de `/admin/*`:** Dividir `/admin` em `/admin/suppliers`, `/admin/cost-centers` e `/admin/contracts` (redirecionando `/admin` para `/admin/suppliers` e protegendo o acesso via guarda de papel `ADMIN`), cada uma com listagem, criação e ações conectadas aos endpoints `PATCH` e `reparent` já existentes em `schema.d.ts`.
* **Modularidade para evolução futura:** Manter os componentes de contrato e boletim organizados de forma modular sobre os tipos de `client.ts` / `schema.d.ts` para facilitar a inclusão de linhas de serviço na Fase 3 sem alterar a estrutura principal dos layouts.
* **Cobertura de testes em duas camadas:** Configurar Vitest + React Testing Library para lógica pura e componentes interativos críticos (mockando `apiClient` com fixtures tipadas contra `schema.d.ts`), e Playwright para testes E2E contra o backend/BFF reais utilizando um banco PostgreSQL dedicado (`contract_measurement_e2e`) no `compose.yml` com script idempotente de seed/reset.

## Non-Goals

* Alterações de schema, endpoints, regras de negócio ou RBAC (Role-Based Access Control) no backend FastAPI ou no BFF Next.js.
* Implementação de cadastro detalhado de contratos com linhas de serviço (itens detalhados de medição por contrato) ou seleção de linhas de serviço em boletins (postergado para a Fase 3).
* Paginação server-side na listagem ou árvore de centros de custo.

## Critical User Journeys (CUJs)

### CUJ 1: Acompanhamento de Saúde Contratual e Árvore de Centros de Custo
* **Given:** Usuário autenticado acessa `/contracts` em desktop, tablet ou mobile.
* **When:** A página carrega os dados de saúde dos contratos e rollups dos centros de custo.
* **Then:** Skeletons são exibidos durante a busca; em seguida, os contratos exibem cards com valor total, consumido, reservado, disponível e % de consumo em barra segmentada, e os centros de custo aparecem em árvore hierárquica responsiva.

### CUJ 2: Gestão Administrativa em Rotas Separadas
* **Given:** Usuário com perfil `ADMIN` acessa `/admin` (redirecionado para `/admin/suppliers`) ou diretamente `/admin/cost-centers` ou `/admin/contracts`.
* **When:** Visualiza a listagem, cria um novo registro, edita/desativa via `PATCH` ou move um centro de custo via `reparent`.
* **Then:** Cada entidade é gerenciada em sua própria rota, a mutação exibe feedback via toast e a listagem/árvore reflete o estado atualizado via `refetch()` sem recarregar a página.

### CUJ 3: Ciclo de Boletim e Aprovação em Mobile e Desktop
* **Given:** Usuário `OPERATOR` cria/submete um boletim (registro de medição e rateio por centro de custo) em `/bulletins` e um `APPROVER` acessa `/approvals` (inclusive em viewport mobile `<768px`).
* **When:** O operador pré-visualiza o rateio via `apiClient.previewAllocations` (com debounce de 300ms), submete o boletim e o aprovador aprova, rejeita (com motivo) ou conclui (com nota fiscal).
* **Then:** As ações funcionam tanto em tabela (`md+`) quanto em cards responsivos (`<768px`) compartilhando os mesmos dialogs de confirmação/rejeição/conclusão, com validação inline e feedback via toast.

--------------------------------------------------------------------------------

## Technical Plan (Architecture)

### 1. Arquitetura em Camadas no Frontend

A aplicação mantém o BFF Next.js (`src/app/api/*` e `src/lib/bff/*`) inalterado e organiza a camada de UI em três níveis explícitos:

```text
App Router Pages (src/app/**/page.tsx)
   ├── Layout & Auth Context (AppShell + SessionContext)
   ├── Admin Role Guard (src/app/admin/layout.tsx — exige role ADMIN)
   ▼
Feature Modules (src/components/<domain>/*)
   ├── contracts/   (ContractHealthCard, CostCenterTree)
   ├── bulletins/   (BulletinForm, BulletinList)
   ├── approvals/   (ApprovalQueue — com dialogs internos de rejeição/conclusão)
   └── admin/       (AdminSubNav, SupplierManager, CostCenterManager, ContractManager)
   ▼
UI Primitives (src/components/ui/* — shadcn/ui + Tailwind CSS v4)
   ▼
BFF Client (src/lib/api/client.ts — callbacks onUnauthorized/onForbidden + tipagem schema.d.ts)
   ▼
Next.js BFF (/api/auth/*, /api/proxy/*) ──► FastAPI Backend ──► PostgreSQL (compose.yml)
```

### 2. Fundação Tailwind CSS v4 + shadcn/ui (Next.js 16 / React 19)

* Inicializar o `shadcn/ui` via CLI (`npx shadcn@latest init`, tema base `neutral`, modo claro) configurando Tailwind CSS v4 (`@tailwindcss/postcss` em `globals.css` com `@import "tailwindcss";` e tokens CSS de tema) e `components.json`.
* Instalar `lucide-react`, `clsx`, `tailwind-merge`, `class-variance-authority` e `sonner` (toasts) junto à inicialização.
* Instalar e gerar os primitivos `shadcn/ui` em `src/components/ui/` via `npx shadcn@latest add button card input label select table badge dialog sheet progress skeleton separator sonner`.
* Configurar ESLint (`eslint`, `eslint-config-next`, `eslint.config.mjs`) para que `npm run lint` funcione na verificação.
* Envolver a aplicação em `src/app/layout.tsx` com `<Toaster />` global e remover estilos legados de `globals.css`.
* Executar um smoke check imediato após `npx shadcn@latest init` + configuração do Vitest para confirmar compatibilidade de peer dependencies e build com React 19 (`^19.0.0`) e Next.js 16 (`^16.0.0`).

### 3. Navegação, Sessão, RBAC e Responsividade (`AppShell`)

* Expor `SessionContext` (`useSession`) dentro de `AppShell.tsx` fornecendo `{ user, isLoading, logout }` às páginas filhas sem duplicar chamadas `/api/proxy/auth/me`.
* Centralizar tratamento de erros de autenticação/autorização em `bffFetch` (`src/lib/api/client.ts`) via callbacks configuráveis (`onUnauthorized` redirecionando para `/login` em `401` fora de `/login`, e `onForbidden` exibindo toast de permissão negada em `403`).
* Matriz de navegação por papel (`UserMe.role`):
  * `OPERATOR`: `/contracts`, `/bulletins`.
  * `APPROVER`: `/contracts`, `/approvals`.
  * `ADMIN`: `/contracts`, `/bulletins`, `/approvals`, `/admin/suppliers`, `/admin/cost-centers`, `/admin/contracts`.
* Em `md+`, exibir barra superior horizontal com links filtrados pelo papel; em `<768px`, usar um `Sheet` acionado por botão hambúrguer.
* Para listas com ações densas (`/bulletins`, `/approvals`, `/admin/*`), manter `Dialog`s de edição/reparent/rejeição/conclusão e estado de formulário **fora** dos branches responsivos (instância única compartilhada), alternando apenas a visualização de leitura entre `Table` (`md+`) e `Card`s empilhados (`<768px`) sem duplicar IDs de `Label`/`htmlFor`. Em `/contracts`, utilizar `ContractHealthCard` em todos os viewports.

### 4. Separação das Rotas Administrativas (`/admin/*`)

* Criar `src/app/admin/layout.tsx` com guarda de papel (`user.role === "ADMIN"`, exibindo `Skeleton` enquanto `isLoading` e aviso `403` sem montar os managers para outros papéis) e `AdminSubNav` persistente entre:
  * `/admin/suppliers` — listagem, criação (`POST`), edição de razão social e ativação/desativação (`PATCH /api/proxy/suppliers/{id}`).
  * `/admin/cost-centers` — árvore visual, criação (`POST`), edição de nome/status (`PATCH /api/proxy/cost-centers/{id}`) e movimentação hierárquica (`POST /api/proxy/cost-centers/{id}/reparent`) via `Dialog` que filtra o próprio nó e seus descendentes da lista de pais válidos.
  * `/admin/contracts` — listagem, criação (`POST`) e edição de datas/valor/status (`PATCH /api/proxy/contracts/{id}`).
* Manter `src/app/admin/page.tsx` redirecionando para `/admin/suppliers` via `redirect("/admin/suppliers")` para preservar compatibilidade com links existentes.
* Estender `src/lib/api/client.ts` apenas com os métodos `updateSupplier`, `updateCostCenter`, `reparentCostCenter` e `updateContract` já tipados em `src/lib/api/schema.d.ts`, usando padrão consistente de `refetch()` após cada mutação.

### 5. Resumos Contratuais e Árvore de Centros de Custo

* **Resumo Contratual (`ContractHealthCard`):**
  * Exibir `total_value`, `consumed_balance` (medições concluídas), `reserved_balance` (boletins submetidos/aprovados em andamento), `available_balance` e `consumed_percentage` formatados em BRL (`Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" })`) com `tabular-nums`.
  * Barra de progresso segmentada diferenciando **Consumido** e **Reservado** sobre `total_value`: guardar `total_value <= 0` (retornando `0%`) e limitar `reservedPct` a `Math.min(rawReservedPct, 100 - consumedPct)` para evitar overflow acima de `100%` (exibindo badge de alerta caso `consumed + reserved > total`).
  * Conversão para `Number` restrita ao cálculo visual das barras e formatação de exibição; payloads de API permanecem como strings decimais.
* **Árvore de Centros de Custo (`CostCenterTree`):**
  * Função pura `buildCostCenterTree(items)` em `src/lib/domain/cost-center-tree.ts` recebendo nós normalizados (`CostCenterNodeInput`, unificando `CostCenter.id` e `CostCenterRollup.cost_center_id`), ordenando por `path` (fallback `code`), protegendo contra ciclos (`visited` set) e promovendo nós órfãos (cujo `parent_id` não existe na lista) à raiz (`depth: 0`, `isOrphan: true`).
  * Em `lg+`: Tree-Table expansível/recolhível exibindo código, nome, status (`Badge`), alocação direta e alocação da subárvore.
  * Em `<1024px`: lista em `Card`/accordion com indentação limitada (máximo 2 níveis visuais) e chip de `path` com `truncate` e tooltip/título completo.

### 6. Estratégia de Testes em Duas Camadas

1. **Testes Unitários e de Componente (Vitest + React Testing Library + `jsdom`):**
   * Focados em lógica pura (`buildCostCenterTree`, formatadores/clamping em `utils.ts`) e fluxos interativos críticos (`ContractHealthCard`, `CostCenterTree`, `BulletinForm`, `ApprovalQueue`) com `apiClient` mockado diretamente e fixtures tipadas contra `components["schemas"][...]` de `schema.d.ts`.
2. **Testes E2E (Playwright contra Backend + BFF Reais em PostgreSQL):**
   * Utilizar o serviço `db` (`postgres:17-alpine`) definido em `compose.yml`, criando e utilizando um banco específico para testes (`contract_measurement_e2e`) sem alterar o banco de desenvolvimento (`contract_measurement`).
   * Novo script Python idempotente (`backend/src/infrastructure/seed_e2e.py`) utilizando a stack existente (`asyncpg`, `alembic upgrade head` e modelos/views PostgreSQL do projeto) para garantir a criação do banco `contract_measurement_e2e`, limpar tabelas (`TRUNCATE ... RESTART IDENTITY CASCADE`) e popular dados determinísticos (`ADMIN`, `OPERATOR`, `APPROVER`, fornecedores, árvore de centros de custo e contratos).
   * Playwright configurado com `workers: 1`, projetos desktop (`1280x720`) e mobile (`390x844`), executando reset/seed antes da suíte/spec e subindo FastAPI (`DATABASE_URL` apontando para `contract_measurement_e2e`) + Next.js para validar os CUJs 1, 2 e 3.

--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative A: Manter `/admin` em Página Única com Abas em Vez de Rotas Separadas

* **Pros:** Menor número de arquivos de rota em `src/app/admin/` e transição instantânea entre os 3 cadastros sem navegação de URL.
* **Cons:** Concentra estado, formulários e listagens de 3 domínios distintos em um único ponto de entrada, dificultando deep-linking, controle de permissões por rota e crescimento independente de cada cadastro.
* **Reason for Rejection:** Rejected by author: definiu-se que cada um dos 3 cadastros administrativos deve ter sua própria rota e tela independente (`/admin/suppliers`, `/admin/cost-centers`, `/admin/contracts`).

### Alternative B: Testar Apenas com Mocks (Vitest) ou Apenas E2E (Playwright)

* **Pros:** Menor custo inicial de configuração de ferramentas e menor tempo de execução no CI.
* **Cons:** Testes apenas mockados não detectam regressões reais de integração com BFF/FastAPI (cookies, CSRF, RBAC, serialização); testes apenas E2E são mais lentos para validar lógica de árvore, clamping e interações isoladas de formulário.
* **Reason for Rejection:** Rejected by author: optou-se por manter as duas camadas (testes unitários/componente mockados + E2E contra o backend real em PostgreSQL de testes).

### Alternative C: Responsividade de Tabelas Apenas via `overflow-x-auto`

* **Pros:** Implementação imediata mantendo o markup de `<table>` idêntico em todos os viewports.
* **Cons:** Em telas de 360px–414px, tabelas financeiras com múltiplas colunas e ações exigem rolagem horizontal constante e escondem o contexto da linha durante a ação.
* **Reason for Rejection:** Rejected by author: substituída por cards empilhados em `<768px` e tabelas em `md+` com dialogs compartilhados fora das branches responsivas.

--------------------------------------------------------------------------------

## Non-Functional Requirements

* **Precisão Financeira:** valores monetários e percentuais continuam trafegando como strings decimais (`schema.d.ts`); conversões numéricas são restritas à renderização visual de barras de progresso (limitadas entre `0` e `100`) e formatação `Intl.NumberFormat`, com `tabular-nums` para alinhamento vertical.
* **Segurança e Sessão:** o BFF (`/api/auth/*`, `/api/proxy/*`) permanece inalterado; o frontend não armazena tokens em `localStorage`, protege `/admin/*` via `RoleGuard` (`ADMIN`), e trata `401` (redirecionamento para `/login`) e `403` (toast/aviso mantendo o layout íntegro) de forma centralizada em `apiClient`.
* **Acessibilidade:** primitivos `shadcn/ui` (Radix UI) devem preservar foco por teclado em dialogs/sheets, IDs únicos de `Label` + `htmlFor` e contraste compatível com WCAG AA via tokens de tema.
* **Build e Tipagem:** `tsc --noEmit`, `eslint .` e `next build` devem passar sem erros ou supressões `@ts-ignore`.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create/Modify

#### 1. Configuração, Lint, Estilo Base e Testes

 1. `frontend/package.json` (**Modify**)
    * **Type / Scope:** Package manifest
    * **Proposed Changes:** Adicionar dependências de UI (`tailwindcss`, `@tailwindcss/postcss`, `clsx`, `tailwind-merge`, `class-variance-authority`, `lucide-react`, `sonner` e pacotes Radix gerenciados pelo `shadcn` CLI), lint (`eslint`, `eslint-config-next`) e testes (`vitest`, `@vitejs/plugin-react`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`, `@playwright/test`), mantendo `lint` e `typecheck` e adicionando scripts `test`, `test:watch` e `test:e2e`.
 2. `frontend/eslint.config.mjs` (**Create**)
    * **Type / Scope:** ESLint flat config
    * **Proposed Changes:** Configurar `eslint-config-next` (`core-web-vitals` e `typescript`) para habilitar `npm run lint`.
 3. `frontend/postcss.config.mjs` (**Create**)
    * **Type / Scope:** PostCSS configuration
    * **Proposed Changes:** Configurar o plugin `@tailwindcss/postcss` para compilar Tailwind CSS v4 no Next.js 16.
 4. `frontend/components.json` (**Generated via `npx shadcn@latest init`**)
    * **Type / Scope:** shadcn/ui CLI configuration
    * **Proposed Changes:** Gerado automaticamente pela CLI definindo aliases (`@/components`, `@/lib/utils`), tema base `neutral` e `src/app/globals.css`.
 5. `frontend/src/app/globals.css` (**Modify**)
    * **Type / Scope:** Global stylesheet
    * **Proposed Changes:** Substituir as classes CSS manuais atuais por `@import "tailwindcss";` e tokens CSS de tema (`--background`, `--foreground`, `--primary`, `--destructive`, `--muted`, `--border`, etc.).
 6. `frontend/src/lib/utils.ts` (**Create**)
    * **Type / Scope:** UI utility module
    * **Proposed Changes:** Exportar `cn(...inputs)`, `formatCurrencyBRL(value: string | number | null | undefined): string` (fallback `"R$ 0,00"`), `formatDateBR(isoDate: string | null | undefined): string` (fallback `"—"`), `computeContractBarSegments(health: ContractHealth)` (clamping `0..100` com guarda `total_value <= 0`) e mapeamentos `getBulletinStatusBadgeVariant` / `getContractStatusBadgeVariant` (aceitando `string` com fallback `"outline"`).
 7. `frontend/vitest.config.ts` (**Create**)
    * **Type / Scope:** Test runner configuration
    * **Proposed Changes:** Configurar Vitest com ambiente `jsdom`, alias `@/*` e setup `src/test/setup.ts`.
 8. `frontend/src/test/setup.ts` (**Create**)
    * **Type / Scope:** Test setup
    * **Proposed Changes:** Registrar `@testing-library/jest-dom` e mocks de `matchMedia` e `ResizeObserver`.
 9. `frontend/playwright.config.ts` (**Create**)
    * **Type / Scope:** E2E test configuration
    * **Proposed Changes:** Configurar `workers: 1`, projetos `desktop` (`1280x720`) e `mobile` (`390x844`), `baseURL: "http://127.0.0.1:3000"`, e `webServer` coordenando FastAPI (porta `8000`, `DATABASE_URL` apontando para `contract_measurement_e2e`) e Next.js (porta `3000`, `BACKEND_INTERNAL_URL=http://127.0.0.1:8000`).

#### 2. Camada de Domínio UI e Cliente BFF

10. `frontend/src/lib/api/client.ts` (**Modify**)
    * **Type / Scope:** BFF HTTP client
    * **Proposed Changes:** Re-exportar `BulletinStatus` e `ContractStatus` de `schema.d.ts`; adicionar handlers configuráveis `setAuthHandlers({ onUnauthorized, onForbidden })` em `bffFetch`; adicionar `updateSupplier`, `updateCostCenter`, `reparentCostCenter` e `updateContract` tipados contra `schema.d.ts`.
11. `frontend/src/lib/domain/cost-center-tree.ts` (**Create**)
    * **Type / Scope:** Pure UI domain helper
    * **Proposed Changes:** Definir `CostCenterNodeInput` e `CostCenterTreeNode` (`id`, `code`, `name`, `path`, `parentId`, `isActive`, `depth`, `isOrphan`, `directAllocatedAmount?`, `subtreeAllocatedAmount?`, `children`) e implementar `buildCostCenterTree(items)` com ordenação por `path`/`code`, detecção de ciclos via `Set` e promoção de nós órfãos para raiz (`depth: 0`, `isOrphan: true`).

#### 3. Primitivos `shadcn/ui` (`frontend/src/components/ui/*`)

12. `frontend/src/components/ui/{button,card,input,label,select,table,badge,dialog,sheet,progress,skeleton,separator,sonner}.tsx` (**Generated via `npx shadcn@latest add`**)
    * **Type / Scope:** Reusable UI primitives
    * **Proposed Changes:** Instalar todos os primitivos via `npx shadcn@latest add button card input label select table badge dialog sheet progress skeleton separator sonner` sem implementação manual do zero.

#### 4. Layout Global, Shell e Componentes de Domínio

13. `frontend/src/app/layout.tsx` (**Modify**) — Montar `<Toaster />` global e aplicar classes base de tipografia/fundo no `<body>`.
14. `frontend/src/components/AppShell.tsx` (**Modify**) — Expor `SessionContext` (`useSession`), registrar `onUnauthorized`/`onForbidden` no `apiClient`, filtrar links de navegação por `user.role` (`OPERATOR`, `APPROVER`, `ADMIN`), renderizar barra horizontal em `md+` e `Sheet` em `<768px`.
15. `frontend/src/components/contracts/ContractHealthCard.tsx` (**Create**) — Receber `health: ContractHealth`, exibir valores formatados em BRL com `tabular-nums`, barra de progresso segmentada (Consumido + Reservado com guarda contra overflow `>100%`) e `Badge` de status.
16. `frontend/src/components/contracts/CostCenterTree.tsx` (**Create**) — Receber `nodes: CostCenterTreeNode[]`, estado inicial expandido nos nós raiz, suporte opcional a ações por linha (`renderActions?` para `CostCenterManager`), Tree-Table em `lg+` e lista/accordion com indentação limitada (máx. 2 níveis) + chips de `path` truncados em `<1024px`.
17. `frontend/src/components/bulletins/BulletinForm.tsx` (**Create**) — Receber `contracts`, `costCenters` e callback `onCreated: () => void`; gerenciar rateio dinâmico, pré-visualização com debounce de 300ms via `apiClient.previewAllocations`, validação inline (campos obrigatórios, soma das alocações = `100.00%`) e feedback via `toast`.
18. `frontend/src/components/bulletins/BulletinList.tsx` (**Create**) — Receber `bulletins` e `onChanged: () => void`; renderizar `Table` (`md+`) e `Card`s (`<768px`) com `Badge` de status e ações (`Submit`, `Reopen`, `Cancel`) com feedback via `toast`.
19. `frontend/src/components/approvals/ApprovalQueue.tsx` (**Create**) — Receber `bulletins` e `onChanged: () => void`; exibir filas `SUBMITTED` e `APPROVED` em `Table` (`md+`) e `Card`s (`<768px`), mantendo `Dialog`s únicos (rejeição com motivo obrigatório e conclusão com nota fiscal obrigatória) fora das branches responsivas.
20. `frontend/src/components/admin/AdminSubNav.tsx` (**Create**) — Navegação responsiva entre `/admin/suppliers`, `/admin/cost-centers` e `/admin/contracts`.
21. `frontend/src/components/admin/SupplierManager.tsx` (**Create**) — Auto-fetch de fornecedores com `Skeleton`, criação (`POST`), edição/ativação (`PATCH`) em `Dialog` único, e `refetch()` pós-mutação com `toast`.
22. `frontend/src/components/admin/CostCenterManager.tsx` (**Create**) — Auto-fetch de centros de custo com `Skeleton`, `CostCenterTree` com ações, criação (`POST`), edição (`PATCH`) e `Dialog` de reparenting (`POST .../reparent`) filtrando o próprio nó e seus descendentes.
23. `frontend/src/components/admin/ContractManager.tsx` (**Create**) — Auto-fetch de contratos e fornecedores com `Skeleton`, criação (`POST`), edição de datas/valor/status (`PATCH`) em `Dialog` único, e `refetch()` pós-mutação com `toast`.

#### 5. Páginas do App Router (`frontend/src/app/*`)

24. `frontend/src/app/login/page.tsx` (**Modify**) — Substituir marcação nativa por `Card`, `Input`, `Label`, `Button` e feedback inline/toast de erro.
25. `frontend/src/app/contracts/page.tsx` (**Modify**) — Busca client-side com `Skeleton`, estado vazio explícito, grid responsivo de `ContractHealthCard` e `CostCenterTree`.
26. `frontend/src/app/bulletins/page.tsx` (**Modify**) — Busca client-side com `Skeleton`, estado vazio explícito, `BulletinForm` e `BulletinList`.
27. `frontend/src/app/approvals/page.tsx` (**Modify**) — Busca client-side com `Skeleton`, estado vazio explícito e `ApprovalQueue`.
28. `frontend/src/app/admin/layout.tsx` (**Create**) — Envolver sub-rotas com `AppShell`, `RoleGuard` (`ADMIN` obrigatório, exibindo `Skeleton` durante carregamento de sessão e aviso `403` para outros papéis) e `AdminSubNav`.
29. `frontend/src/app/admin/page.tsx` (**Modify**) — Redirecionar via `redirect("/admin/suppliers")`.
30. `frontend/src/app/admin/suppliers/page.tsx` (**Create**) — Renderizar `SupplierManager`.
31. `frontend/src/app/admin/cost-centers/page.tsx` (**Create**) — Renderizar `CostCenterManager`.
32. `frontend/src/app/admin/contracts/page.tsx` (**Create**) — Renderizar `ContractManager`.

#### 6. Infraestrutura de Seed E2E (PostgreSQL) e Suíte de Testes

33. `backend/src/infrastructure/seed_e2e.py` (**Create**)
    * **Type / Scope:** Backend E2E database seed & reset CLI
    * **Proposed Changes:** Script idempotente usando a stack existente (`asyncpg`, `alembic` / SQLAlchemy) que garante a existência do banco `contract_measurement_e2e` no PostgreSQL do `compose.yml`, executa `TRUNCATE ... RESTART IDENTITY CASCADE` nas tabelas de domínio e insere massa determinística (usuários `admin@e2e.local`, `operator@e2e.local`, `approver@e2e.local`, fornecedores, árvore de centros de custo em 3 níveis e contratos ativos).
34. `frontend/src/test/fixtures/api-fixtures.ts` (**Create**) — Fixtures de `UserMe`, `Supplier`, `CostCenter`, `Contract`, `ContractHealth`, `CostCenterRollup` e `Bulletin` tipadas estritamente contra `src/lib/api/schema.d.ts`.
35. `frontend/src/lib/domain/__tests__/cost-center-tree.test.ts` (**Create**) — Testes unitários de montagem hierárquica, ordenação por `path`/`code`, proteção contra ciclos e promoção de nós órfãos.
36. `frontend/src/lib/__tests__/utils.test.ts` (**Create**) — Testes unitários de `formatCurrencyBRL`, `formatDateBR`, `computeContractBarSegments` (`total_value <= 0`, clamping `<= 100%`) e mapeamento de status para `Badge`.
37. `frontend/src/components/contracts/__tests__/ContractHealthCard.test.tsx` (**Create**) — Testes de componente para exibição BRL, barra segmentada e alerta de sobre-alocação.
38. `frontend/src/components/contracts/__tests__/CostCenterTree.test.tsx` (**Create**) — Testes de componente para expansão/recolhimento e renderização responsiva.
39. `frontend/src/components/bulletins/__tests__/BulletinForm.test.tsx` (**Create**) — Testes de componente para alocações, pré-visualização com debounce (`previewAllocations`), validação de 100% e toast.
40. `frontend/src/components/approvals/__tests__/ApprovalQueue.test.tsx` (**Create**) — Testes de componente para aprovar, rejeitar (dialog com motivo obrigatório) e concluir (dialog com nota fiscal obrigatória).
41. `frontend/e2e/auth-and-contracts.spec.ts` (**Create**) — E2E Playwright cobrindo login, guarda RBAC, saúde contratual e árvore de centros de custo em desktop (`1280x720`) e mobile (`390x844`).
42. `frontend/e2e/admin-routes.spec.ts` (**Create**) — E2E Playwright cobrindo `/admin/suppliers`, `/admin/cost-centers` (incluindo `reparent`) e `/admin/contracts`.
43. `frontend/e2e/bulletin-lifecycle.spec.ts` (**Create**) — E2E Playwright cobrindo criação/submissão por `OPERATOR` e aprovação/conclusão por `APPROVER` contra o PostgreSQL `contract_measurement_e2e`.

### Verification Plan

* **Smoke Check Inicial (React 19 + Next 16 + Tailwind v4):** Validar `npx shadcn@latest init`, `npm run build` e `npm run test` logo após configurar a base antes de implementar os componentes de domínio.
* **Compilation / Typecheck:** `npm run typecheck` (`tsc --noEmit`) e `npm run build` (`next build`) em `frontend/`.
* **Linting:** `npm run lint` (`eslint .`) em `frontend/`.
* **Unit & Component Tests:** `npm run test` (Vitest + React Testing Library) cobrindo `cost-center-tree.ts`, `utils.ts`, `ContractHealthCard`, `CostCenterTree`, `BulletinForm` e `ApprovalQueue` com `apiClient` mockado e fixtures tipadas contra `schema.d.ts`.
* **E2E Tests:** `npm run test:e2e` (Playwright, `workers: 1`) executando os fluxos definidos nos CUJs 1, 2 e 3 contra o backend FastAPI + BFF Next.js conectados ao banco PostgreSQL `contract_measurement_e2e` (`compose.yml`), com reset/seed idempotente via `seed_e2e.py`.

--------------------------------------------------------------------------------

*Drafted with EGM*
