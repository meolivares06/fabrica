---

description: "Tareas de implementación de 001-nucleo"
---

# Tasks: Núcleo de la Fábrica de PRs (MVP)

**Input**: Design documents from `specs/001-nucleo/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: obligatorios. La constitución v1.1.0 (principio V) exige TDD estricto: cada tarea de
prueba se entrega en un commit **rojo** (`TDD: rojo`) que falla, y la tarea de implementación que
la sigue en un commit **verde** (`TDD: verde`) que la hace pasar; un `refactor` opcional después.
Las tareas de configuración, documentación y ejemplos son exentas.

**Organization**: una fase por historia; cada fase entra por un PR con `uv run ruff check`,
`uv run mypy src` y `uv run pytest` en verde.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: puede hacerse en paralelo (archivos distintos, sin dependencias pendientes)
- **[Story]**: historia de spec.md (US1…US6)
- Rutas relativas a la raíz del repo `factory/`

## Path Conventions

Proyecto único: `src/fabrica/`, `tests/`, `examples/` (ver plan.md, «Project Structure»).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: proyecto Python instalable, herramientas del gate y CI.

- [X] T001 Crear `pyproject.toml` con el paquete `fabrica` (Python 3.12, `src/` layout, sin dependencias de ejecución), script `fabrica = "fabrica.cli:main"` y grupo `dev` con pytest, ruff y mypy (research.md R-11)
- [X] T002 Crear el esqueleto de paquetes vacíos según plan.md: `src/fabrica/__init__.py`, `src/fabrica/dominio/__init__.py`, `src/fabrica/aplicacion/__init__.py`, `src/fabrica/etapas/__init__.py`, `src/fabrica/adaptadores/__init__.py`, `src/fabrica/infra/__init__.py`, `src/fabrica/tablero/__init__.py`, `tests/unit/`, `tests/contract/`, `tests/integration/`, `tests/fakes/`
- [X] T003 [P] Configurar ruff y mypy (modo estricto para `src/`) en `pyproject.toml` y pytest con `testpaths = ["tests"]` y marcador `integration`
- [X] T004 [P] Crear `.gitignore` con `.venv/`, `__pycache__/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/` y `.fabrica/estado/`
- [X] T005 [P] Crear `.github/workflows/ci.yml` que corra `uv sync`, `uv run ruff check`, `uv run mypy src` y `uv run pytest` en Ubuntu y Windows con Python 3.12
- [X] T006 Crear `tests/test_humo.py` que importe `fabrica` y comprobar que `uv sync && uv run pytest` pasa

**Checkpoint**: `uv run ruff check && uv run mypy src && uv run pytest` en verde; CI en verde.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: dominio, contratos, configuración, estado, eventos, git y orquestador. Bloquea todas
las historias.

**⚠️ CRITICAL**: ninguna historia empieza antes de terminar esta fase.

### Modelos y contratos

- [X] T007 [P] Escribir pruebas de los modelos en `tests/unit/test_modelos.py`: `Ok`/`Reintentar`/`Bloquear` (data-model.md ResultadoEtapa), `Trabajo` serializa y deserializa a JSON sin pérdida (data-model.md Trabajo.*), `Bloque.rama` sigue `fabrica/<spec>-<unidad>-b<n>` (data-model.md Bloque.rama) y `Bloque.estado` solo admite sus cinco valores (data-model.md Bloque.estado)
- [X] T008 Implementar los modelos en `src/fabrica/dominio/modelos.py` (Unidad, Tarea, Bloque, Trabajo, EstadoEtapa, ResultadoEtapa, Comando, Consumo) como dataclasses, con `Trabajo.id` = `<spec>-<unidad>-b<n>` (data-model.md Trabajo.id), con `Bloque.rama` y `Bloque.estado` según data-model.md Bloque.rama y data-model.md Bloque.estado
- [X] T009 [P] Escribir pruebas de eventos en `tests/unit/test_eventos.py`: cada tipo de contracts/eventos.md se serializa a una línea JSON con `tipo`, `trabajo`, `fecha`, `datos`, y un tipo desconocido se lee sin error
- [X] T010 Implementar los eventos de dominio en `src/fabrica/dominio/eventos.py` según contracts/eventos.md
- [X] T011 Definir los puertos `Etapa`, `Agente`, `RepositorioRemoto`, `Gate`, `Revisor`, `Checklist`, `AlmacenEstado`, `BusEventos` y los tipos `ContextoTrabajo`, `PedidoAgente`, `RespuestaAgente`, `PR`, `ResultadoGate` en `src/fabrica/puertos.py` según contracts/puertos.md. Solo define tipos sin comportamiento (exento de commit rojo); lo cubren las baterías de contrato

### Configuración

- [X] T012 [P] Escribir pruebas de configuración en `tests/unit/test_config.py`: carga el ejemplo de contracts/fabrica-toml.md; rechaza con la ruta del campo un campo desconocido, `gate.comandos` vacío, `pruebas.globs`/`pruebas.marcadores_debilitamiento`/`pruebas.puntuales` faltantes, un marcador que no compila, un `cmd` puntual sin `{archivos}`, `timeout_s <= 0`, `topes.*` < 1, `tablero.puerto` fuera de 1024–65535; aplica los valores por defecto de `topes` y `tablero`; agrega `tasks.md` a `tdd.exentas`; y `FABRICA_BUILDER_MODEL`, `FABRICA_REVIEWER_MODEL`, `FABRICA_PLANNER_MODEL`, `FABRICA_BOARD_PORT` mandan sobre el archivo
- [X] T013 Implementar `src/fabrica/config.py` con `tomllib`: `cargar(raiz) -> Configuracion` y error `ConfiguracionInvalida(campo, motivo)`, cubriendo las reglas de data-model.md Configuracion.rama_base, data-model.md Configuracion.gate.comandos, data-model.md Configuracion.preparacion.comandos, data-model.md Configuracion.pruebas.globs, data-model.md Configuracion.pruebas.marcadores_debilitamiento, data-model.md Configuracion.pruebas.puntuales, data-model.md Configuracion.tdd.exentas, data-model.md Configuracion.modelos.builder/revisor/planificador, data-model.md Configuracion.agentes.<rol>.prompt/estandares, data-model.md Configuracion.topes.intentos_construccion/rondas_correccion, data-model.md Configuracion.tablero.puerto y data-model.md Comando.timeout_s (FR-001, FR-002, FR-034)
- [X] T014 [P] Escribir pruebas en `tests/unit/test_config_pipeline.py`: rechaza un nombre de etapa no registrado o repetido, `verificar` después de `gate` o `publicar`, y `revisar` ausente o después de `listo` (data-model.md Configuracion.pipeline, FR-015)
- [X] T015 Implementar la validación del pipeline contra un registro de nombres en `src/fabrica/config.py` (data-model.md Configuracion.pipeline)
- [X] T016 [P] Escribir pruebas en `tests/unit/test_config_estado_ignorado.py`: si `.fabrica/estado/` no está ignorado por git en el proyecto, la carga falla con un mensaje claro (FR-004)
- [X] T017 Implementar la comprobación con `git check-ignore` en `src/fabrica/config.py`

### tasks.md

- [X] T018 [P] Escribir pruebas del parser en `tests/unit/test_tasks_md.py` con un `tasks.md` de ejemplo en `tests/fakes/tasks_ejemplo.md`: fases con historia → unidad `USn`, fases sin historia → `setup`/`foundational`/`polish`; tareas con `[ ]`/`[x]`/`[X]`, `[P]` y `[USn]`; error con número de línea ante una tarea mal formada o un ID repetido; `resolver_spec(raiz, "001")` encuentra `specs/001-*` y falla con mensaje claro si hay cero o varias carpetas (data-model.md Tarea.id, data-model.md Tarea.hecha, data-model.md Unidad.id, data-model.md Unidad.spec)
- [X] T019 Implementar `src/fabrica/dominio/tasks_md.py` con las expresiones de research.md R-12: `leer(path) -> list[Unidad]` y `unidad(path, id)`, sin distinguir mayúsculas en el id (FR-005); incluye `resolver_spec` (data-model.md Unidad.spec, data-model.md Unidad.id, data-model.md Tarea.id, data-model.md Tarea.hecha)
- [X] T020 [P] Escribir pruebas en `tests/unit/test_requisitos.py`: extrae los `FR-\d{3}[a-z]?` y `SC-\d{3}` citados en la sección de una historia de `spec.md` y en las tareas de la unidad, sin duplicados y en orden (data-model.md Unidad.requisitos)
- [X] T021 Implementar `requisitos(spec_md, unidad)` en `src/fabrica/dominio/tasks_md.py` (data-model.md Unidad.requisitos)

### Estado, eventos y consumo

- [X] T022 [P] Escribir la batería de contrato de `AlmacenEstado` en `tests/contract/contrato_almacen.py` (función reutilizable por cualquier implementación) y su uso en `tests/contract/test_almacen_json.py`: guardar/cargar idénticos, `listar`, eventos en orden, consumo agregado, y un fallo simulado durante `guardar` deja la versión anterior intacta
- [X] T023 Implementar `src/fabrica/adaptadores/almacen_json.py`: `job.json` atómico (temporal + `os.replace`), `eventos.jsonl` y `consumo.jsonl` solo agregar, `carpeta(id)` con `logs/` y `ronda-<n>/` (research.md R-8; data-model.md Trabajo.*, Registro de consumo)
- [X] T024 [P] Escribir la batería de contrato de `BusEventos` en `tests/contract/contrato_bus.py` y `tests/contract/test_bus_memoria.py`: cada evento publicado queda en el almacén y llega a cada suscriptor en orden
- [X] T025 Implementar `src/fabrica/adaptadores/bus_memoria.py`
- [X] T026 [P] Escribir pruebas del bloqueo en `tests/unit/test_lock.py`: un segundo `adquirir` sobre el mismo trabajo falla; un lock con PID inexistente se considera huérfano y se reemplaza (FR-033)
- [X] T027 Implementar `src/fabrica/infra/lock.py` con `os.open(O_CREAT | O_EXCL)` (research.md R-8)

### git

- [X] T028 [P] Crear el helper `tests/fakes/repos.py` que arma un repo git temporal con remoto bare, rama base y commits de ejemplo para pruebas de integración
- [X] T029 [P] Escribir pruebas de integración en `tests/integration/test_git.py`: crear worktree y rama desde `origin/<base>`, `estado_limpio`, `commits_desde(sha)` con archivos y trailers, `diff`, `show(sha, archivo)`, `checkout --detach` y vuelta a la rama, `push` al remoto bare, eliminar worktree
- [X] T030 Implementar `src/fabrica/infra/git.py` con `subprocess.run` y listas de argumentos (research.md R-4)

### Orquestador y arranque

- [ ] T031 [P] Escribir pruebas en `tests/unit/test_orquestador.py` con etapas falsas: recorre el pipeline en orden; `Reintentar(volver_a)` vuelve a la etapa indicada; aplica `topes.intentos_construccion` y `topes.rondas_correccion` y bloquea al superarlos (data-model.md Trabajo.intentos_construccion, Trabajo.ronda); `Bloquear` registra `bloqueo` y detiene; guarda `job.json` tras cada etapa; emite `etapa_iniciada`/`etapa_terminada`/`bloqueado`; usa el `pipeline` guardado en el trabajo y no el de la config al retomar (data-model.md Trabajo.pipeline)
- [ ] T032 Implementar `src/fabrica/aplicacion/orquestador.py` (research.md R-7) con topes y pipeline fijo del trabajo (data-model.md Trabajo.intentos_construccion, data-model.md Trabajo.ronda, data-model.md Trabajo.pipeline, data-model.md Trabajo.bloqueo)
- [ ] T033 Escribir pruebas en `tests/unit/test_arranque.py`: `arranque` registra las etapas e implementaciones iniciales; cada nombre del pipeline de la config se resuelve a su etapa; un nombre no registrado falla con mensaje claro (FR-036, FR-037)
- [ ] T034 Implementar el registro de etapas e implementaciones en `src/fabrica/arranque.py` (único lugar que importa adaptadores concretos) (FR-036)
- [ ] T035 [P] Escribir pruebas en `tests/unit/test_cli.py`: cada subcomando de contracts/cli.md llama a su caso de uso con los argumentos parseados y devuelve el código de salida del caso de uso; error de configuración → código 1
- [ ] T036 Implementar `src/fabrica/cli.py` con `argparse` sin lógica propia y stubs de casos de uso en `src/fabrica/aplicacion/casos_uso.py` (FR-031)

### Dobles de herramientas externas

- [ ] T037 [P] Crear `tests/fakes/claude_falso.py` y su lanzador en el `PATH` de las pruebas: lee un guion JSON (commits a crear, archivos a escribir, informe a dejar, consumo a reportar) y emite stream-json con un evento `result`
- [ ] T038 [P] Crear `tests/fakes/gh_falso.py` y su lanzador: simula `pr list/create/comment/ready/view` y `api` de comentarios guardando el estado en un JSON temporal

**Checkpoint**: dominio, configuración, estado, git y orquestador probados; las historias pueden
empezar.

---

## Phase 3: User Story 1 - Llevar una unidad hasta un PR en borrador con gate en verde (Priority: P1) 🎯 MVP

**Goal**: `fabrica run <spec> <unidad>` muestra el plan, espera aprobación, prepara, comprueba la
base, construye, verifica con evidencia, corre el gate y abre un PR en borrador.

**Independent Test**: con un repo temporal, un `tasks.md` de una unidad, `.fabrica/` válido y los
dobles de `claude` y `gh`, `run --aprobar` termina con un PR en borrador y las casillas marcadas
solo para las tareas hechas.

### Tests for User Story 1 ⚠️ (rojo antes de cada implementación)

- [ ] T039 [P] [US1] Escribir la batería de contrato de `Gate` en `tests/contract/contrato_gate.py` y `tests/contract/test_gate_shell.py`: corre en orden, se detiene en el primer fallo, un `timeout_s` agotado cuenta como fallo con `expiro=True`, la salida queda en el log (data-model.md Comando.timeout_s)
- [ ] T040 [P] [US1] Escribir la batería de contrato de `Agente` en `tests/contract/contrato_agente.py` y `tests/contract/test_claude_code.py` (con el doble): el entorno del proceso no tiene `GH_TOKEN`/`GITHUB_TOKEN`/`GH_ENTERPRISE_TOKEN`, tiene `GH_CONFIG_DIR` vacío y `credential.helper` vacío; un `git push` desde el agente falla; el log recibe las líneas a medida que llegan; el consumo se lee del evento `result`; un error devuelve `ok=False`
- [ ] T041 [P] [US1] Escribir la batería de contrato de `RepositorioRemoto` en `tests/contract/contrato_remoto.py` y `tests/contract/test_github_gh.py` (con el doble): `abrir_pr_borrador` dos veces sobre la misma rama devuelve el mismo PR; `comentar` dos veces con el mismo marcador deja un comentario; `marcar_listo` es idempotente; `estado_pr` devuelve `abierto`/`mergeado`/`cerrado`
- [ ] T042 [P] [US1] Escribir pruebas de la etapa preparar en `tests/integration/test_etapa_preparar.py`: corre `preparacion.comandos` en el worktree; un fallo devuelve `Bloquear` con el diagnóstico; no repite si `hash_preparacion` no cambió (data-model.md Configuracion.preparacion.depende_de, Trabajo.hash_preparacion)
- [ ] T043 [P] [US1] Escribir pruebas de la etapa gate_base en `tests/integration/test_etapa_gate_base.py`: corre el gate sobre la base limpia; si falla, `Bloquear` sin llamar al agente; reutiliza el resultado si `sha_base_verde` coincide con la base (data-model.md Trabajo.sha_base_verde, FR-009a)
- [ ] T044 [P] [US1] Escribir pruebas de la etapa construir en `tests/integration/test_etapa_construir.py`: arma el pedido con tareas, secciones de spec, plan y estándares (contracts/agentes.md, Builder); usa el modelo `modelos.builder`; registra consumo y eventos `agente_iniciado`/`agente_terminado`; `informe.json` con `estado: bloqueado` devuelve `Bloquear` con la pregunta (FR-012)
- [ ] T045 [P] [US1] Escribir pruebas de la etapa verificar (básica) en `tests/integration/test_etapa_verificar.py`: rechaza worktree sucio, ausencia de commits nuevos, tarea marcada sin cambios, casilla marcada fuera del bloque; devuelve `Reintentar(volver_a="construir")` con el diagnóstico (FR-013)
- [ ] T046 [P] [US1] Escribir pruebas de la etapa gate en `tests/integration/test_etapa_gate.py`: un fallo devuelve `Reintentar(volver_a="construir")` con la salida del comando; en verde guarda el resultado por SHA (FR-016, FR-017)
- [ ] T047 [P] [US1] Escribir pruebas de la etapa publicar en `tests/integration/test_etapa_publicar.py`: hace push y abre PR en borrador contra `rama_base` con las tareas en el cuerpo; no repite push ni PR si `publicaciones` ya tiene el SHA ; si el host rechaza el push o marca conflicto con la base, `Bloquear` con el motivo sin reescribir historia (caso límite «La rama base avanzó…») (data-model.md Trabajo.publicaciones, FR-018, FR-030)
- [ ] T048 [US1] Escribir la prueba de integración del caso de uso en `tests/integration/test_run_us1.py`: sin aprobación no crea rama (código 4, data-model.md Trabajo.plan_aprobado_en); con `--aprobar` recorre preparar → gate_base → construir → verificar → gate → publicar y deja un PR en borrador; una unidad sin tareas pendientes no crea trabajo; una fase sin historia anterior con tareas pendientes en la base impide empezar (FR-006a)

### Implementation for User Story 1

- [ ] T049 [P] [US1] Implementar `src/fabrica/adaptadores/gate_shell.py` (`shell=True`, `timeout`, log) según research.md R-5
- [ ] T050 [P] [US1] Implementar `src/fabrica/adaptadores/claude_code.py`: `claude -p --output-format stream-json --verbose --model … --allowedTools … --disallowedTools … --append-system-prompt-file … --add-dir …`, entorno filtrado de research.md R-3 con comentario `shortcut:` del límite de mismo usuario, log en vivo y consumo del evento `result` (research.md R-2)
- [ ] T051 [P] [US1] Implementar `src/fabrica/adaptadores/github_gh.py` según contracts/puertos.md (RepositorioRemoto) y research.md R-9
- [ ] T052 [P] [US1] Crear los prompts base en `src/fabrica/prompts/builder.md` (TDD estricto con trailer `TDD:`, alcance, sin push, informe.json según contracts/agentes.md, y «cambio mínimo completo»: la solución más chica que cumple la tarea, sin opciones, abstracciones, configuración ni dependencias que la tarea no pida, reutilizando lo que ya existe en el repo; nunca recorta pruebas, validación ni manejo de errores)
- [ ] T053 [P] [US1] Implementar `src/fabrica/etapas/preparar.py` (data-model.md Configuracion.preparacion.depende_de, data-model.md Trabajo.hash_preparacion)
- [ ] T054 [P] [US1] Implementar `src/fabrica/etapas/gate_base.py` (data-model.md Trabajo.sha_base_verde)
- [ ] T055 [US1] Implementar `src/fabrica/etapas/construir.py` (arma el pedido, llama al puerto `Agente`, lee y valida `informe.json`)
- [ ] T056 [US1] Implementar `src/fabrica/etapas/verificar.py` con las comprobaciones de FR-013
- [ ] T057 [P] [US1] Implementar `src/fabrica/etapas/gate.py`
- [ ] T058 [US1] Implementar `src/fabrica/etapas/publicar.py` (data-model.md Trabajo.publicaciones); push sin `--force`
- [ ] T059 [US1] Implementar el caso de uso `run` en `src/fabrica/aplicacion/casos_uso.py`: carga config y unidad, arma el plan (un bloque, FR-006), lo muestra y pide aprobación (o `--aprobar`), crea o retoma el trabajo, adquiere el lock y delega en el orquestador; registra las etapas de US1 en `src/fabrica/arranque.py` (data-model.md Trabajo.plan_aprobado_en, data-model.md Trabajo.id)

**Checkpoint**: US1 funciona sola con los dobles: PR en borrador con gate verde.

---

## Phase 4: User Story 2 - Rechazar pruebas debilitadas y ciclos TDD inválidos (Priority: P1)

**Goal**: la verificación rechaza marcadores de debilitamiento, pruebas borradas o vaciadas y
ciclos rojo → verde → refactor inválidos, citando archivo, línea o commit.

**Independent Test**: con guiones del doble de `claude` que agregan `fit(`, borran un
`*.spec.ts`, hacen un verde sin rojo o un rojo que ya pasa, `run` rechaza cada intento y tras 3
queda bloqueado (código 2).

### Tests for User Story 2 ⚠️

- [ ] T060 [P] [US2] Escribir pruebas en `tests/unit/test_debilitamiento.py`: detecta en líneas agregadas de archivos de prueba cada marcador de `pruebas.marcadores_debilitamiento` (ejemplos Angular: `xit(`, `xdescribe(`, `fit(`, `fdescribe(`, `.skip(`, `.only(`, `test.fixme(`; ejemplo Python: `@pytest.mark.skip`), ignora archivos que no son de prueba, y detecta archivos de prueba borrados o vaciados; cada hallazgo trae archivo, línea y marcador (data-model.md Configuracion.pruebas.globs, Configuracion.pruebas.marcadores_debilitamiento, FR-014)
- [ ] T061 [P] [US2] Escribir pruebas en `tests/unit/test_tdd_clasificacion.py`: clasifica archivos en pruebas/producción/exentos por globs; lee el trailer `TDD:`; acepta rojo → verde → refactor; rechaza rojo con producción, verde o refactor con pruebas, producción sin rojo previo, refactor sin verde previo y commit sin trailer que toca producción (data-model.md Commit clasificado.tipo, Configuracion.tdd.exentas, FR-010a)
- [ ] T062 [P] [US2] Escribir pruebas de integración en `tests/integration/test_tdd_ejecucion.py` con un repo temporal en Python y `pruebas.puntuales = uv run pytest {archivos}`: un rojo cuya prueba falla y un verde que la pasa se aceptan; un rojo cuya prueba ya pasa se rechaza citando el commit; un refactor que rompe la prueba se rechaza; repite la preparación si cambian los archivos de `preparacion.depende_de` entre commits; al final el worktree vuelve a la rama (data-model.md Configuracion.pruebas.puntuales, FR-014a)
- [ ] T063 [US2] Escribir la prueba de integración en `tests/integration/test_run_us2.py`: cada guion inválido produce `Reintentar` con el motivo citado y, al tercer intento, `Bloquear` con código de salida 2

### Implementation for User Story 2

- [ ] T064 [P] [US2] Implementar `src/fabrica/dominio/debilitamiento.py` (data-model.md Configuracion.pruebas.globs, data-model.md Configuracion.pruebas.marcadores_debilitamiento)
- [ ] T065 [P] [US2] Implementar la clasificación y las reglas en `src/fabrica/dominio/tdd.py` (research.md R-6) (data-model.md Commit clasificado.tipo, data-model.md Configuracion.tdd.exentas)
- [ ] T066 [US2] Implementar la ejecución commit por commit (checkout detached, pruebas puntuales por glob con `{archivos}`, preparación condicionada, vuelta a la rama) en `src/fabrica/etapas/verificar.py` usando `src/fabrica/dominio/tdd.py` (data-model.md Configuracion.pruebas.puntuales, data-model.md Configuracion.preparacion.depende_de)
- [ ] T067 [US2] Integrar debilitamiento y TDD en `src/fabrica/etapas/verificar.py` como controles que no se pueden desactivar (FR-015)

**Checkpoint**: US1 + US2: ningún PR sale con pruebas debilitadas ni ciclo TDD inválido.

---

## Phase 5: User Story 3 - Revisión independiente con hallazgos verificados y corrección con prueba (Priority: P1)

**Goal**: un revisor sin contexto registra hallazgos con citas literales y contraste; el
orquestador valida, decide el veredicto, comenta una vez por ronda, el builder corrige con TDD y el
PR pasa a listo.

**Independent Test**: con un guion de revisor que registra un `P1` válido, la corrección llega
rojo → verde, la ronda incremental lo marca resuelto y el PR queda listo con un comentario por
ronda.

**Depende de**: US2 (la corrección usa la verificación TDD).

### Tests for User Story 3 ⚠️

- [ ] T068 [P] [US3] Escribir pruebas en `tests/unit/test_citas.py`: una cita literal (con espacios normalizados) dentro de `linea_inicio`–`linea_fin` del archivo en el SHA revisado es válida; una paráfrasis, líneas fuera de rango o un archivo inexistente es inválido (data-model.md Hallazgo.cita, Hallazgo.archivo, Hallazgo.linea_inicio, Hallazgo.linea_fin, FR-022)
- [ ] T069 [P] [US3] Escribir pruebas en `tests/unit/test_contraste.py`: exige una fila por requisito de la unidad; cada `no_cumple` referencia un hallazgo abierto; rechaza resultados fuera de `cumple`/`no_cumple`/`no_aplica` (data-model.md Contraste)
- [ ] T070 [P] [US3] Escribir pruebas en `tests/unit/test_veredicto.py`: rechaza severidades fuera de `P1`/`P2`/`P3` e IDs repetidos; en rondas incrementales rechaza la desaparición de un hallazgo previo; hay cambios pendientes si queda un `P1` o `P2` abierto, no con solo `P3` (data-model.md Hallazgo.severidad, Hallazgo.id, Hallazgo.estado, FR-023)
- [ ] T071 [P] [US3] Escribir pruebas de la etapa revisar en `tests/integration/test_etapa_revisar.py`: sesión nueva sin `--resume` del builder y con `modelos.revisor`; el pedido no contiene nada del builder (FR-020); diff completo en ronda 0 y desde `sha_revisado` en las siguientes (data-model.md Trabajo.sha_revisado); un informe inválido retoma la misma sesión una vez (data-model.md Trabajo.sesion_revisor) y si sigue inválido devuelve `Bloquear`; si el worktree cambió, `Bloquear` conservando los cambios (FR-024); publica un comentario con marcador `<!-- fabrica:trabajo=<id> ronda=<n> -->` sin duplicarlo (FR-025); emite `hallazgo_registrado`/`hallazgo_resuelto`; registra el consumo del revisor y los eventos `agente_iniciado`/`agente_terminado` (SC-007)
- [ ] T072 [P] [US3] Escribir pruebas de la etapa corregir en `tests/integration/test_etapa_corregir.py`: sin `P1`/`P2` abiertos devuelve `Ok`; con hallazgos llama al builder con ellos y devuelve `Reintentar(volver_a="verificar")`; un hallazgo con `requiere_tdd=true` exige ciclo rojo → verde, uno con `false` acepta un commit exento o verde (data-model.md Hallazgo.requiere_tdd, FR-026); al superar `topes.rondas_correccion` devuelve `Bloquear` con los hallazgos abiertos (FR-027); registra el consumo del builder en la corrección (SC-007)
- [ ] T073 [P] [US3] Escribir pruebas de la etapa listo en `tests/integration/test_etapa_listo.py`: con gate verde en el SHA actual y sin `P1`/`P2` abiertos marca el PR listo una sola vez y emite `pr_listo`; nunca llama a aprobar ni a merge (FR-019, FR-028)
- [ ] T074 [US3] Escribir la prueba de integración en `tests/integration/test_run_us3.py`: recorrido completo con un `P1` corregido en una ronda incremental y PR listo con un comentario por ronda

### Implementation for User Story 3

- [ ] T075 [P] [US3] Implementar `src/fabrica/dominio/citas.py` (validación de citas y contraste, research.md R-13) (data-model.md Hallazgo.cita, data-model.md Hallazgo.archivo, data-model.md Hallazgo.linea_inicio, data-model.md Hallazgo.linea_fin, data-model.md Contraste)
- [ ] T076 [P] [US3] Implementar `src/fabrica/dominio/veredicto.py` (validación de `revision.json` y decisión) (data-model.md Hallazgo.severidad, data-model.md Hallazgo.id, data-model.md Hallazgo.estado, data-model.md Hallazgo.requiere_tdd)
- [ ] T077 [P] [US3] Crear el prompt base `src/fabrica/prompts/revisor.md` (solo lectura, citas literales, contraste por requisito, `revision.json` según contracts/agentes.md)
- [ ] T078 [US3] Implementar el revisor general (puerto `Revisor`) y la etapa `src/fabrica/etapas/revisar.py`; el orquestador escribe `ronda-<n>/hallazgos.json` definitivo (data-model.md Trabajo.sha_revisado, data-model.md Trabajo.sesion_revisor)
- [ ] T079 [US3] Implementar `src/fabrica/etapas/corregir.py`
- [ ] T080 [US3] Implementar `src/fabrica/etapas/listo.py` y registrar revisar, corregir y listo en `src/fabrica/arranque.py`

**Checkpoint**: recorrido del MVP completo: PR listo para revisión humana.

---

## Phase 6: User Story 4 - Retomar, responder bloqueos y cerrar tras el merge (Priority: P2)

**Goal**: `status`, `rework` y `merged`; reanudación sin duplicados.

**Independent Test**: interrumpir `run` en cada etapa con el doble y volver a correrlo: termina
con un PR y un comentario por ronda.

### Tests for User Story 4 ⚠️

- [ ] T081 [P] [US4] Escribir pruebas en `tests/unit/test_proyecciones.py`: a partir de `eventos.jsonl` arma por trabajo unidad, bloque, etapa actual, intento/ronda, PR y bloqueo; ignora tipos desconocidos (FR-039)
- [ ] T082 [P] [US4] Escribir pruebas en `tests/integration/test_reanudar.py`: un corte simulado después de cada etapa (y entre push y guardado) se retoma con `run` desde la última etapa completa, sin PR ni comentarios duplicados (FR-029, FR-030)
- [ ] T083 [P] [US4] Escribir pruebas en `tests/integration/test_rework.py`: guarda la respuesta en `respuestas` y la entrega al agente al retomar la etapa bloqueada; sin respuesta reintenta solo la publicación pendiente si el SHA no cambió; emite `desbloqueado` (data-model.md Trabajo.respuestas, Trabajo.bloqueo)
- [ ] T084 [P] [US4] Escribir pruebas en `tests/integration/test_merged.py`: con PR mergeado marca el bloque `mergeado`, elimina el worktree y emite `mergeado`; con PR abierto o cerrado sin merge lo informa y no cambia nada (FR-032)
- [ ] T085 [P] [US4] Escribir pruebas en `tests/integration/test_status.py`: lista trabajos y el detalle de uno con el formato de contracts/cli.md; dos `run` simultáneos sobre el mismo trabajo → el segundo sale con código 3 (FR-033)

### Implementation for User Story 4

- [ ] T086 [P] [US4] Implementar `src/fabrica/aplicacion/proyecciones.py`
- [ ] T087 [US4] Implementar los casos de uso `status`, `rework` y `merged` en `src/fabrica/aplicacion/casos_uso.py` y la reanudación en `run` (data-model.md Trabajo.respuestas, data-model.md Trabajo.bloqueo, data-model.md Bloque.estado)
- [ ] T088 [US4] Conectar los subcomandos en `src/fabrica/cli.py` con los códigos de salida de contracts/cli.md

**Checkpoint**: la persona opera la fábrica completa desde la CLI.

---

## Phase 7: User Story 5 - Seguir el trabajo en un tablero en vivo (Priority: P2)

**Goal**: `fabrica board` sirve una página local de solo lectura con trabajos, etapas y log en
vivo.

**Independent Test**: con un trabajo que escribe eventos y log, el tablero muestra la etapa
actual y las líneas nuevas en menos de 3 s.

### Tests for User Story 5 ⚠️

- [ ] T089 [P] [US5] Escribir pruebas en `tests/integration/test_tablero.py`: el servidor escucha solo en `127.0.0.1` y en `FABRICA_BOARD_PORT` o `tablero.puerto` (data-model.md Configuracion.tablero.puerto); `GET /api/trabajos` devuelve la proyección; el SSE de eventos y el de log envían una línea nueva en < 3 s (SC-006); `POST`/`PUT`/`DELETE` responden 405 (FR-041); ninguna respuesta incluye prompts ni variables de entorno

### Implementation for User Story 5

- [ ] T090 [US5] Implementar `src/fabrica/tablero/servidor.py` con `ThreadingHTTPServer` y SSE que siguen `eventos.jsonl` y el log del agente o comando en curso (research.md R-10) (data-model.md Configuracion.tablero.puerto)
- [ ] T091 [P] [US5] Crear `src/fabrica/tablero/index.html`: lista de trabajos y bloques, secuencia de etapas con estado, intento/ronda y duración, rol y modelo del agente en curso, log en vivo y motivo de bloqueo; JS sin build y sin acciones
- [ ] T092 [US5] Conectar `fabrica board [--puerto N]` en `src/fabrica/cli.py` y `src/fabrica/aplicacion/casos_uso.py`

**Checkpoint**: el piloto se sigue desde el navegador.

---

## Phase 8: User Story 6 - Extender la fábrica sin tocar el núcleo (Priority: P3)

**Goal**: una etapa nueva se agrega registrándola y declarándola en el pipeline; las baterías de
contrato sirven para implementaciones nuevas.

**Independent Test**: una etapa de ejemplo definida en `tests/` corre en el orden declarado,
cambia el flujo con su resultado y aparece en los eventos, sin cambios en `src/fabrica/`.

### Tests for User Story 6 ⚠️

- [ ] T093 [P] [US6] Escribir pruebas en `tests/integration/test_extension.py`: una etapa `capturas` definida en el test y registrada con la API pública de `src/fabrica/arranque.py` corre en la posición del pipeline; su `Bloquear` detiene el trabajo y aparece en `status`; quitarla del pipeline no exige cambios en el núcleo
- [ ] T094 [P] [US6] Escribir pruebas en `tests/contract/test_baterias_reutilizables.py`: cada batería de `tests/contract/contrato_*.py` se puede ejecutar contra una implementación nueva en memoria definida en el test

### Implementation for User Story 6

- [ ] T095 [US6] Exponer en `src/fabrica/arranque.py` una función pública `registrar_etapa(nombre, fabrica)` y documentar en su docstring cómo agregar una etapa o una implementación de puerto

**Checkpoint**: la fábrica crece agregando código (constitución IX).

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: ejemplo de Angular, dogfooding y documentación.

- [ ] T096 [P] Crear `examples/angular/.fabrica/fabrica.toml` con el ejemplo de contracts/fabrica-toml.md, `examples/angular/.fabrica/prompts/` y `examples/angular/.fabrica/estandares/angular.md` (FR-003)
- [ ] T097 Escribir `tests/unit/test_ejemplos_config.py`: el ejemplo de Angular (`examples/angular/.fabrica/`) y el `.fabrica/` propio de Python cargan y validan con el mismo `src/fabrica/config.py` (SC-009)
- [ ] T098 [P] Crear `.fabrica/fabrica.toml` propio de la fábrica para el dogfooding (pytest, ruff, mypy) según la sección «Dogfooding» de contracts/fabrica-toml.md
- [ ] T099 [P] Escribir `tests/integration/test_sin_secretos.py`: después de un recorrido completo con variables `GH_TOKEN` y `ANTHROPIC_API_KEY` de prueba en el entorno, ningún archivo de `.fabrica/estado/` contiene sus valores (FR-042)
- [ ] T100 [P] Actualizar `README.md` con instalación (`uv tool install git+https://github.com/<usuario>/fabrica`), comandos y enlace a `specs/001-nucleo/quickstart.md`
- [ ] T101 Ejecutar los pasos 1–3 y 5–6 de `specs/001-nucleo/quickstart.md` y anotar el resultado en el PR de esta fase. SC-001 (piloto Angular de punta a punta, paso 4) se valida en la fase 3 de `docs/contexto.md`, fuera de esta spec

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sin dependencias.
- **Foundational (Phase 2)**: depende de Setup; bloquea todas las historias.
- **US1 (Phase 3)**: depende de Foundational.
- **US2 (Phase 4)**: depende de US1 (amplía la etapa `verificar`).
- **US3 (Phase 5)**: depende de US2 (la corrección usa la verificación TDD).
- **US4 (Phase 6)**: depende de US1; conviene después de US3 para cubrir reanudación en revisión.
- **US5 (Phase 7)**: depende de Foundational y de T086 (proyecciones, US4).
- **US6 (Phase 8)**: depende de Foundational (registro y orquestador).
- **Polish (Phase 9)**: depende de las historias que se quieran entregar.

### Within Each User Story

- Cada tarea de prueba se entrega en un commit **rojo** que falla; su implementación en un commit
  **verde**; refactor opcional (constitución V).
- Pruebas de contrato antes de adaptadores; dominio antes de etapas; etapas antes del caso de uso.

### Parallel Opportunities

- Setup: T003, T004, T005.
- Foundational: todas las tareas de prueba [P] (T007, T009, T012, T014, T016, T018, T020, T022,
  T024, T026, T028, T029, T031, T035) y los dobles T037, T038.
- US1: las pruebas T039–T047 en paralelo; luego adaptadores T049–T051 y etapas T053, T054, T057.
- US5 y US6 pueden avanzar en paralelo con US2–US4 una vez hecha T086.

---

## Parallel Example: User Story 1

```bash
# Rojo: baterías de contrato y pruebas de etapas a la vez
Task: "Batería de contrato de Gate en tests/contract/contrato_gate.py"
Task: "Batería de contrato de Agente en tests/contract/contrato_agente.py"
Task: "Batería de contrato de RepositorioRemoto en tests/contract/contrato_remoto.py"
Task: "Pruebas de la etapa preparar en tests/integration/test_etapa_preparar.py"

# Verde: adaptadores independientes
Task: "Implementar src/fabrica/adaptadores/gate_shell.py"
Task: "Implementar src/fabrica/adaptadores/claude_code.py"
Task: "Implementar src/fabrica/adaptadores/github_gh.py"
```

---

## Implementation Strategy

### MVP First

1. Phase 1 (Setup) → PR.
2. Phase 2 (Foundational) → PR.
3. Phase 3 (US1) → PR. **Validar**: PR en borrador con los dobles.
4. Phases 4 y 5 (US2, US3) → un PR cada una. **Validar**: recorrido del MVP completo.

### Incremental Delivery

5. US4 → operación completa por CLI.
6. US5 → tablero para el piloto.
7. US6 → extensión verificada.
8. Polish → ejemplo de Angular, dogfooding, quickstart. Después: instalar con `uv tool install` y
   probar `fabrica status` (guía, Parte C).

### Tamaño de los PRs

Phase 2 es la más grande; si supera ~500 líneas, partirla en dos PRs: (a) modelos, eventos,
puertos, config y tasks.md (T007–T021); (b) estado, lock, git, orquestador, CLI y dobles
(T022–T038).

---

## Notes

- [P] = archivos distintos, sin dependencias pendientes.
- Cada commit lleva el trailer `TDD: rojo|verde|refactor`, salvo los exentos.
- Verificar que cada prueba falla antes de implementar.
- Detenerse en cada checkpoint para validar la historia.
