# Piloto: la fábrica en el proyecto `features` (Parte E)

Repo objetivo: `meolivares06/features` (Angular 22, base `main`, CI en GitHub Actions). Spec 001,
una unidad por PR, con `fabrica merged` entre una y otra.

| Unidad | Tareas | PR | Resultado |
|---|---|---|---|
| `setup` | T001–T003 | #2 | mergeado |
| `foundational` | T004–T013 | #5 | mergeado (2 rondas de revisión) |
| `US1` (MVP) | T014–T028 | #7 | mergeado con un hallazgo P2 abierto (ver 6) |

El ciclo completo funciona: plan aprobado, builder con rojo/verde, verificación, gate, PR en
borrador, revisor independiente (halló defectos reales) y corrección. Los hallazgos de abajo son
fallos del motor o de su configuración, y son la materia de la spec 002.

## Hallazgos

1. **Trailer `TDD:`** — el agente añade `Co-Authored-By` en otro párrafo y git no reconoce `TDD:`.
   *Corregido en el motor* (PR #15): ambos van juntos en el último párrafo.
2. **Archivos sin comportamiento** — `.gitkeep`, `playwright.config.ts` y carpetas de solo tipos
   (`models/`, `ports/`) no admiten un rojo. *Hoy:* `tdd.exentas` del proyecto. *Idea:* exención
   declarativa por tipo de archivo; `.gitkeep` exento por defecto.
3. **El builder no regenera `package-lock.json`** — no puede correr `npm install`. Una tarea que
   añade una dependencia bloquea el trabajo. *Hoy:* se regeneró a mano en el worktree. *Idea:* paso
   del orquestador en `preparar` o lista de comandos permitidos configurable.
4. **`{archivos}` con varios archivos** — `ng test --include a b` falla; pide `--include` por
   archivo. *Hoy:* comando `node -e` en la config. *Idea:* ejecutar la prueba puntual archivo por
   archivo (o `{archivo}`). El ejemplo `examples/angular` y `contracts/fabrica-toml.md` traen el
   comando que no sirve.
5. **Reporter HTML de Playwright** — con una prueba e2e que falla, sirve el reporte y bloquea hasta
   agotar el tiempo (600 s por intento; consumió dos intentos). *Hoy:* `open: 'never'` en el
   proyecto y e2e puntual solo en Chromium. *Idea:* el ejemplo debe traerlo; la fábrica podría
   exportar `CI=1` a los comandos del gate.
6. **Pruebas para código que ya existe** — un hallazgo del revisor «falta la prueba de X» no se
   puede corregir con rojo → verde: la prueba pasa de entrada. La corrección se agotó en 2 rondas
   y `rework` no reinicia las rondas. *Idea:* tipo de commit `TDD: caracterización` (la prueba debe
   pasar y debe romperse al quitar el código, comprobado por el orquestador).
7. **Rangos de tareas** — el builder cita `T018-T028` y la verificación busca cada ID por
   separado («tareas marcadas sin cambios que las respalden»). *Hoy:* regla en el prompt del
   proyecto. *Idea:* aceptar rangos en el parser o añadir la regla al prompt del motor.
8. **Reescribir historia** — el builder no puede (`reset`, `filter-branch`), así que cualquier
   error de formato en un commit exige intervención humana. *Idea:* que el orquestador ofrezca
   reescribir mensajes de commit en un worktree propio.

## Sin problema

- Avisos de deprecación de npm (`dts-resolver`): `warn`, no detienen `npm ci`.

## Por verificar

- Si `claude` lee el `CLAUDE.md` del repo objetivo (corre con `cwd` en el worktree).
- Si `estandares = ["../CLAUDE.md"]` funciona y si se lee la copia de la rama base.
