# Quickstart — validar 001-nucleo

Guía para comprobar que el núcleo funciona. Los detalles de configuración están en
[contracts/fabrica-toml.md](contracts/fabrica-toml.md) y los comandos en
[contracts/cli.md](contracts/cli.md).

## Requisitos

- Python 3.12 y `uv`.
- `git`, `gh` autenticado con un token de permisos mínimos (contenido y PRs del repo objetivo).
- `claude` (Claude Code CLI) autenticado.
- Para el piloto: el proyecto Angular con `npm run lint`, `npm run test:ci` y `npm run e2e`
  funcionando (fase 2 de `docs/contexto.md`).

## 1. Pruebas de la fábrica

```bash
uv sync
uv run ruff check
uv run mypy src
uv run pytest
```

**Esperado**: todo en verde. Las pruebas de integración usan repos git temporales y dobles de
`claude` y `gh`; no llaman a GitHub ni a modelos reales.

## 2. Instalación como herramienta

```bash
uv tool install git+https://github.com/<usuario>/fabrica
fabrica status
```

**Esperado**: fuera de un proyecto con `.fabrica/`, `fabrica status` explica que falta la
configuración y sale con código 1. Dentro de uno sin trabajos, informa que no hay trabajos.

## 3. Validación de configuración (sin efectos)

En el proyecto Angular, copiar `examples/angular/.fabrica/` y ajustar la rama base. Romper a
propósito un campo (p. ej. quitar `pruebas.marcadores_debilitamiento`) y correr
`fabrica run 001 setup`.

**Esperado**: código 1, mensaje con el campo faltante, sin rama ni worktree creados (FR-002).

## 4. Recorrido completo (piloto, SC-001)

```bash
fabrica board &            # abrir http://127.0.0.1:8765
fabrica run 001 setup      # aprobar el plan cuando lo muestre
```

**Esperado**:

1. Muestra el plan y espera la aprobación.
2. Crea `fabrica/001-setup-b1`, prepara el entorno y comprueba el gate sobre la base.
3. El builder hace commits rojo → verde → refactor; la verificación y el gate pasan.
4. Abre un PR en borrador, el revisor comenta una vez por ronda y el PR termina listo.
5. El tablero muestra cada etapa y el log en vivo.
6. Tras el merge humano: `fabrica merged 001-setup-b1` → bloque mergeado, worktree liberado.
7. `fabrica run 001 US1` arranca desde la base actualizada.

## 5. Controles (SC-002, SC-003, SC-010)

Con un doble de builder (`tests/fakes/`) que agrega `fit(`, borra un `*.spec.ts`, hace un commit
verde sin rojo o un rojo cuya prueba ya pasa: la verificación rechaza el intento citando archivo,
línea o commit, y tras 3 intentos el trabajo queda bloqueado (código 2).

## 6. Reanudación (SC-004)

Cortar `fabrica run` (Ctrl+C) en distintas etapas y volver a correrlo.

**Esperado**: retoma desde la última etapa completa; al final hay un PR y un comentario por ronda.
