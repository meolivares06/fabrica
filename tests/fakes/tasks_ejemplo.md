# Tasks: Ejemplo

## Format: `[ID] [P?] [Story] Description`

- **[P]**: puede hacerse en paralelo

---

## Phase 1: Setup (Shared Infrastructure)

- [X] T001 Crear el proyecto Angular
- [ ] T002 [P] Configurar lint

---

## Phase 2: Foundational (Blocking Prerequisites)

- [x] T003 Crear el servicio base en src/app/core/api.service.ts

---

## Phase 3: User Story 1 - Listar pedidos (Priority: P1) 🎯 MVP

### Tests for User Story 1

- [ ] T004 [P] [US1] Prueba del listado en src/app/pedidos/lista.component.spec.ts (FR-001)

### Implementation for User Story 1

- [ ] T005 [US1] Implementar el listado en src/app/pedidos/lista.component.ts (FR-001, SC-002)

---

## Phase 4: User Story 2 - Filtrar pedidos (Priority: P2)

- [X] T006 [US2] Filtro por estado en src/app/pedidos/filtro.ts

---

## Phase 5: Polish & Cross-Cutting Concerns

- [ ] T007 [P] Actualizar README.md

## Dependencies & Execution Order

- Setup primero.
