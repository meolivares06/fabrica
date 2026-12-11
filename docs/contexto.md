# Contexto y decisiones — Fábrica de PRs

> Documento de traspaso entre sesiones. Resume lo decidido hasta ahora y dónde retomar.
> Última actualización: 2026-12-10 (estado de 001-nucleo: fase 4 hecha en rama, sin push).

## Objetivo

1. Construir una **fábrica de PRs en Python**. Toma un `tasks.md` aprobado (Spec Kit) y lo lleva hasta PRs pequeños, listos para aprobación humana, usando agentes de IA para implementar y revisar.
2. Usar esa fábrica para implementar un **proyecto Angular**, también especificado con Spec Kit.

La fuente de inspiración es `../fabrica-de-prs-referencia.md`: la transcripción de la fábrica de otro proyecto (ProRoute). Es **insumo** para escribir nuestras specs, no una spec a copiar.

## Decisiones tomadas

| # | Decisión | Motivo |
|---|---|---|
| D-1 | La fábrica vive en su propio directorio/repo `factory/`, que se sube a GitHub | Motor reutilizable, versionable e independiente del stack del proyecto objetivo |
| D-2 | **Motor separado de la configuración.** El repo `factory` contiene el motor genérico. Cada proyecto objetivo tiene una carpeta `.fabrica/` con lo específico: comandos del gate, áreas y rutas, rama base, prompts/estándares de agentes, checklists, dependencias. También guarda el estado de los trabajos, ignorado por Git | En la referencia, todo vivía en el repo del proyecto y el motor quedó atado a Maven/Helm/Jira (`fabrica.py` de 273 KB) |
| D-3 | La fábrica se instala como herramienta (`uv tool install` / `pipx` desde el repo) y se ejecuta **desde el checkout del proyecto**: `fabrica run 001 US2` | Misma experiencia que la referencia ("funciona dentro del proyecto") sin acoplar el código |
| D-4 | Dos procesos Spec Kit independientes, cada uno con **su propia constitución**: uno para la fábrica y otro para el proyecto Angular | Son productos distintos, con stacks y reglas distintos |
| D-5 | La primera versión de la fábrica se implementa **a mano** (agente + `speckit-implement`). Cuando el núcleo funcione, la fábrica implementa sus propias specs siguientes (dogfooding, con `.fabrica/` propio y gate de Python) | Resuelve el huevo y la gallina |
| D-6 | El MVP se parece al **modo simple** de la referencia: un builder por bloque y un único revisor | Es el esqueleto más compacto con los mismos controles |
| D-7 | **Solo modelos de Claude** en todos los roles | Decisión del usuario (2026-12-10) |
| D-8 | **El modelo más capaz va donde una decisión condiciona todo lo demás:** el planificador y el revisor. El builder usa un modelo más económico. Cada rol tiene su modelo configurable | Un mal plan o un error que el revisor deja pasar cuesta más que muchas tareas del builder. El planificador corre pocas veces, así que su costo total es bajo. La referencia usaba el modelo más barato para planificar y necesitaba validación fuerte y 3 reintentos |
| D-9 | **Fable no se usa por ahora.** Modelos: Opus 5.5 y Sonnet 5.5 | Decisión del usuario (2026-12-10). Fable cuesta 2× Opus por token |
| D-10 | **La independencia del revisor viene de no tener contexto, no del modelo.** Sesión nueva, sin nada del builder; puede ser el mismo modelo | Decisión del usuario (2026-12-10). Reemplaza la regla de que revisor y builder usen modelos distintos |
| D-11 | **Abierta a extensión, cerrada a modificación (OCP).** Agregar una etapa al proceso, una interfaz visual, otro agente, otro host de Git o un checklist se hace **agregando** código, sin tocar el núcleo. Ver «Arquitectura» | Decisión del usuario (2026-12-10). Escalabilidad. Evita el monolito de la referencia (`fabrica.py` de 273 KB) |
| D-12 | **Tablero HTML** de solo lectura (`fabrica board`) que muestra planes, bloques con sus etapas y el log en vivo del trabajo en ejecución. Una versión mínima entra en `001-nucleo` | Decisión del usuario (2026-12-10). Hace falta para seguir el piloto sin abrir carpetas |
| D-13 | **Sin contenedores por ahora.** Los agentes corren sin credenciales del host ni herramientas de publicación; el contenedor es opcional a futuro (constitución v1.0.1) | Decisión del usuario (2026-12-10). Piloto local más rápido; el orquestador ya impide que los agentes publiquen |
| D-14 | **TDD estricto** rojo → verde → refactor, en commits separados, para todo cambio de comportamiento: lo que hace el builder y la implementación de la propia fábrica. El orquestador lo verifica commit por commit (constitución v1.1.0) | Decisión del usuario (2026-12-10). Una prueba que nunca falló no demuestra nada; el ciclo en commits lo hace verificable |

## Principios a conservar de la referencia

- **El orquestador verifica, no confía.** El resumen de un agente no es evidencia. Lo son `git status`, `git log`, las casillas de `tasks.md` y el gate.
- **Agentes sin efectos externos.** Sin push ni `gh`. Push, PR, comentarios y etiquetas los hace el orquestador.
- **Revisor independiente = agente sin contexto** (D-10): sesión nueva, sin el historial, los informes ni el razonamiento del builder; solo recibe el diff, la spec y los estándares. Prompt y rol propios, solo lectura. Puede usar el mismo modelo que el builder. La independencia se refuerza con la verificación determinista: citas literales, contraste con la spec fila por fila y pruebas que fallan antes del arreglo.
- **Contra pruebas debilitadas:** rechazar `.skip`, `xit`, `.only`, `@Disabled` o el borrado de pruebas.
- **Citas literales verificadas** en hallazgos y pares prueba↔implementación.
- **Sin supuestos:** si falta una definición, el agente se bloquea con una pregunta concreta y la persona responde con `rework`.
- **Reintentos con tope** (3 por tarea, 2 vueltas de revisión) y después se bloquea.
- **TDD estricto (D-14):** commit rojo con la prueba que falla, commit verde con el código que la hace pasar y refactor opcional; también para las correcciones.
- **Estado en disco, reanudable e idempotente** (sin comentarios duplicados en el PR).
- **PRs sin apilar:** el bloque siguiente arranca desde la rama base después del merge del anterior.
- **Personas en tres momentos:** aprobar la spec/tasks, aprobar el plan de bloques y aprobar y hacer merge de cada PR. La fábrica nunca aprueba ni hace merge.

## Qué NO copiar de la referencia

- Lo propio de ProRoute: Maven/Java, Helm, Azure DevOps, Jira, outbox, checklists de Logística y UI-07.
- Dos recorridos conviviendo (clásico y simple): elegir uno.
- El gate que duplica el CI a mano: mejor que el gate **ejecute los comandos declarados** en `.fabrica/` y que el CI use los mismos (p. ej. `npm run verify`).
- El aprendizaje continuo que aprueba reglas sin revisión humana. Si se hace, que sea al final y con aprobación humana.
- El planificador con el modelo más barato: acá usa el más capaz (D-8).

## Arquitectura (D-11: abierta a extensión)

Va a la constitución como principio. El núcleo define **contratos**; lo variable entra por **puntos de extensión**.

| Punto de extensión | Contrato (puerto) | Implementaciones iniciales | Ejemplos futuros |
|---|---|---|---|
| Etapas del proceso | `Etapa`: recibe el contexto del trabajo y devuelve un resultado (`ok`, `reintentar`, `bloquear` con motivo) | planificar, construir, verificar, gate, publicar PR, revisar, corregir | revisión de seguridad, capturas de pantalla, revisión de accesibilidad, revisión humana intermedia |
| Pipeline | Lista ordenada de etapas **declarada en configuración** (`.fabrica/`), no fija en el código | el recorrido del MVP | recorridos distintos por proyecto o por tipo de historia |
| Agentes | `Agente.ejecutar(rol, prompt, cwd, herramientas) -> resultado` | Claude Code | otra CLI o la API directa |
| Host de código | `RepositorioRemoto`: push, PR, comentarios, etiquetas | GitHub (`gh`) | GitLab, Azure DevOps |
| Gate | `Gate`: comandos declarados en `.fabrica/` | comandos de shell | gates por área o por cambios |
| Revisores y checklists | `Revisor` y `Checklist` registrables | revisor general | configuración, seguridad, pantallas compartidas |
| Estado | `AlmacenEstado` | archivos JSON | SQLite u otro |
| Interfaces | Todas usan una **capa de aplicación** (casos de uso: `run`, `status`, `rework`, `merged`…) | CLI | tablero web, API HTTP, bot de chat |
| Notificaciones | **Eventos de dominio** (`trabajo_creado`, `etapa_iniciada`, `etapa_terminada`, `pr_abierto`, `hallazgo_registrado`, `bloqueado`…) publicados en un bus y guardados en un registro | log en consola y archivo | tablero en vivo, Jira, Slack, métricas de consumo |

Reglas:

- **El núcleo no conoce implementaciones concretas.** Depende de los contratos; las implementaciones se registran al arrancar (inyección de dependencias o *entry points* de Python para plugins externos).
- **La CLI no tiene lógica.** Traduce argumentos a casos de uso. Una interfaz visual futura llama a los mismos casos de uso y lee los mismos eventos.
- **Toda observación del proceso sale de eventos**, no de leer archivos internos. Así el tablero, Jira o el consumo se agregan como suscriptores sin tocar el orquestador.
- **Los controles deterministas no son opcionales.** Verificación del orquestador, anti-debilitamiento de pruebas y validación de citas forman parte del núcleo: una etapa nueva puede sumar controles, nunca saltear estos.
- **Sin sobreingeniería en el MVP.** `001-nucleo` define los contratos y el bus de eventos, con **una** implementación de cada uno. El sistema de plugins externos (entry points) se agrega cuando haga falta la segunda implementación.
- Pruebas de contrato por puerto: cualquier implementación nueva tiene que pasar la misma batería.

## Tablero (D-12)

`fabrica board` abre una página HTML local, de solo lectura, que se actualiza sola.

**Qué muestra**

- **Planes e historias:** cada historia con sus bloques y el estado de cada bloque (pendiente, esperando dependencia o aprobación, en curso, listo, mergeado, bloqueado).
- **Etapas de cada bloque:** la secuencia del pipeline (planificar → construir → verificar → gate → PR → revisar → corregir → listo) con la etapa actual resaltada, el intento o la ronda, la duración y el resultado de cada una.
- **Trabajo en ejecución:** el agente que está corriendo (rol y modelo), la tarea actual, el **log en vivo** y, si está bloqueado, el motivo o la pregunta pendiente.
- **Detalle al elegir un trabajo:** historial de eventos, informes, hallazgos con su estado, logs del gate y enlace al PR.

**Cómo encaja en la arquitectura (D-11)**

- Es **un suscriptor más** de los eventos de dominio y lee los logs; no consulta el estado interno del orquestador ni tiene lógica propia. Llama a los mismos casos de uso de consulta que `fabrica status`.
- Es **otro adaptador de interfaz**: cambiarlo por una SPA u otra herramienta no toca el núcleo.
- Actualización en vivo con Server-Sent Events (el log se transmite a medida que se escribe); si no, polling cada pocos segundos.
- Servidor de la biblioteca estándar de Python o uno liviano; HTML sin build (una página con JS simple).

**Seguridad**

- Escucha solo en `127.0.0.1`; puerto configurable (`FABRICA_BOARD_PORT`, por defecto `8765`).
- **Solo lectura:** no aprueba planes, no hace rework ni merge. Las acciones quedan para la CLI (o para una interfaz futura, explícitamente diseñada para eso).
- No muestra prompts ni variables de entorno. Los logs pueden contener datos sensibles: el tablero los muestra tal cual, sin compartirlos fuera de la máquina.

**Alcance**

- `001-nucleo`: versión mínima — lista de trabajos y bloques, etapas con su estado, log en vivo del trabajo en curso y motivo de bloqueo.
- `004-observabilidad`: historial completo, hallazgos y rondas, consumo y tiempos por rol, filtros y vista de planes con dependencias.

## Modelos por rol

| Rol | Modelo inicial | Variable | Por qué |
|---|---|---|---|
| Planificador | `claude-opus-5-5` | `FABRICA_PLANNER_MODEL` | El plan de bloques condiciona toda la historia; corre pocas veces |
| Builder | `claude-sonnet-5-5` | `FABRICA_BUILDER_MODEL` | Muchas llamadas; el orquestador y el gate verifican su trabajo |
| Revisor | `claude-opus-5-5` | `FABRICA_REVIEWER_MODEL` | Es la última red antes de la persona; tiene que ser distinto del builder |

- **Regla:** lo que importa es que el revisor sea un agente sin contexto (D-10), no que use otro modelo. El builder puede subir a Opus en un bloque difícil, aunque el revisor también sea Opus.
- **Fable no se usa por ahora** (D-9). Cuesta el doble que Opus por token y Opus alcanza para el planificador y el revisor.
- **Consumo por rol desde el MVP:** la fábrica registra tokens y costo por rol y por bloque, para decidir cambios de modelo con datos.
- Los IDs de modelo se leen de la configuración, nunca quedan fijos en el código.

## Riesgos a tener presentes

- La restricción de herramientas de una CLI de agentes no aísla credenciales: el proceso del agente corre sin credenciales del host y el token de GitHub tiene permisos mínimos (contenedor opcional, D-13).
- No hay coordinación entre máquinas: los planes y el estado son locales.
- Pensar en Angular desde la primera spec: gate configurable por comandos, áreas por rutas, preparación de `node_modules` y Chromium/Playwright antes del builder.

## Plan de trabajo

| Fase | Qué | Quién |
|---|---|---|
| 0 | Cerrar decisiones abiertas (abajo) | Persona |
| 1 | Spec Kit de la fábrica e implementación manual de `001-nucleo` | Persona + agente |
| 2 | En paralelo: Spec Kit del proyecto Angular (constitución, spec, plan, tasks) y **Preparación a mano**: proyecto Angular, lint, pruebas, Playwright, CI, `npm run verify` | Persona + agente |
| 3 | Piloto: la fábrica implementa **una historia chica** de Angular; medir y corregir la fábrica | Fábrica + persona |
| 4 | Régimen: la fábrica implementa las historias de Angular y sus propias specs siguientes | Fábrica |

### Specs previstas para la fábrica

- `001-nucleo` (MVP):
  - lectura y validación de `tasks.md`
  - worktree y rama por bloque
  - abstracción de agente (`run_agent(rol, prompt, cwd, herramientas)`) para poder cambiar de CLI
  - builder por bloque
  - verificación del orquestador
  - gate configurable desde `.fabrica/`
  - PR en borrador con `gh`
  - revisor único con `hallazgos.json` y citas verificadas
  - corrección con prueba
  - estado reanudable (`job.json`)
  - comandos `run`, `status`, `rework`, `merged`
  - contratos de los puntos de extensión, pipeline declarado en configuración y bus de eventos (D-11)
  - tablero HTML mínimo con etapas por bloque y log en vivo (D-12)
- `002-plan-de-bloques`: planificador, validación de la propuesta, aprobación humana y cortes por tamaño (300–500 líneas).
- `003-dependencias-y-areas`: dependencias entre tareas/historias, `--area`, bloques que esperan aprobación.
- `004-observabilidad`: tablero completo (historial, hallazgos, consumo, dependencias), `--verbose`, consumo de créditos y tiempo.
- `005-aprendizaje` (opcional, al final).

## Decisiones abiertas

- [ ] CLI de agentes. Recomendado: Claude Code, por D-7.
- [x] Modelos: solo Claude, el más capaz en planificador y revisor (D-7, D-8; ver «Modelos por rol»).
- [ ] Nombre y visibilidad del repo de GitHub (público o privado).
- [ ] Rama base de los PR del proyecto Angular (`main` o `develop`).
- [ ] Dónde vive el repo del proyecto Angular (repo propio, recomendado).
- [x] Formato de `.fabrica/`: TOML (`.fabrica/fabrica.toml`, leído con `tomllib`); esquema en `specs/001-nucleo/contracts/fabrica-toml.md`.
- [ ] PRs apilados (stacked): analizar a futuro. Hoy no se apilan; apilar exige propagar correcciones por la cadena y reapuntar PRs tras cada merge.

## Estado y próximo paso

**Fase 1 del plan de trabajo, en curso.** `001-nucleo` tiene constitución (v1.1.0), spec aclarada,
plan y `tasks.md` aprobado (101 tareas). Avance por fase de `tasks.md`:

| Fase de `tasks.md` | Tareas | Estado |
|---|---|---|
| 1. Setup | T001–T006 | ✅ mergeada |
| 2a. Foundational: modelos, eventos, puertos, config, parser de `tasks.md` | T007–T021 | ✅ mergeada |
| 2b. Foundational: almacén JSON, bus, lock, git, orquestador, arranque, CLI, dobles de `claude` y `gh` | T022–T038 | ✅ mergeada (PR #7) |
| 3. US1: `run` hasta un PR en borrador (gate, agente, remoto, etapas preparar → publicar) | T039–T059 | ✅ mergeada (PR #8) |
| 4. US2: pruebas debilitadas y verificación TDD commit por commit | T060–T067 | ✅ mergeada |
| 5. US3: revisor independiente, citas, corrección | T068–T080 | ✅ mergeada (PR #10) |
| 6. US4: `status`, `rework`, `merged`, retomar | T081–T088 | ✅ mergeada (PR #11) |
| 7. US5: tablero | T089–T092 | ✅ mergeada (PR #12) |
| 8. US6: extensión sin tocar el núcleo | T093–T095 | 🔀 rama `001-fase8-us6`, sin push: falta push, PR, CI y merge |
| 9. Pulido | T096–T101 | ⏭️ siguiente |

**Cómo se trabaja cada fase** (guía, Parte C): `/speckit-implement` de una fase en una rama nueva
desde `main` (nombre `001-faseN-<tema>`); TDD estricto con un commit `TDD: rojo` (la prueba
falla) y otro `TDD: verde` por tarea, con el trailer en el mismo párrafo que `Co-Authored-By`;
`uv run ruff check`, `uv run mypy src` y `uv run pytest` en verde antes de cada commit (en el
rojo, todo salvo la prueba nueva); la persona hace push, abre el PR y hace merge.

**Para retomar en una sesión nueva:**

1. Comprobar que el PR de `001-fase8-us6` está mergeado (`gh pr list --state all`) y que el CI
   pasó en Ubuntu y Windows. Si no, arreglar eso antes de seguir.
2. `git checkout main && git pull`, y `/speckit-implement` de la Fase 9 (T096–T101) en
   `001-fase9-pulido`.

**Notas de la implementación que conviene recordar:**

- Antes de dar una fase por terminada, correr también `PYTHONUTF8=0 uv run pytest`: imita a
  Python 3.12 en Windows (el CI). Así aparecieron dos fallas de encoding en los dobles.
- `Ok(cambios={...})`: una etapa devuelve los campos del trabajo que cambia y el orquestador los
  guarda; la etapa nunca escribe `job.json`.
- El pipeline exige `revisar` (FR-015); ya existe (US3), así que un `fabrica.toml` real puede cargar.
- El worktree de cada trabajo vive en `.fabrica/estado/<id>/worktree`; `run` lee `tasks.md` de
  `origin/<base>`, no del checkout local.
- `verificar` acepta una tarea marcada si algún commit la cita (`(T012)`) y cambia algo más que
  `tasks.md`; el prompt del builder (`src/fabrica/prompts/builder.md`) lo exige.
- Pendientes de US1 sin tarea propia: repetir la preparación si cambia un archivo de
  `preparacion.depende_de` a mitad del bloque, y detectar archivos creados fuera del worktree.
- La suite tarda ~3,5 min en esta máquina (repos git reales por prueba de integración).

**Al terminar `001-nucleo`:** instalar con `uv tool install git+https://github.com/<usuario>/fabrica`
y probar `fabrica status`; después, el piloto Angular (fase 3 del plan de trabajo).
- `verificar` aplica siempre debilitamiento (sobre `git diff -U0` de partida..HEAD) y `verificar_tdd`
  (reglas del ciclo y ejecución commit por commit); no se pueden desactivar (FR-015). `verificar_tdd`
  deja el worktree en la rama y con la preparación al día; `Verificar` guarda `hash_preparacion`.
- Los globs de `.fabrica/` se evalúan con `dominio/globs.py` (`**/` admite cero carpetas).
- El doble de `claude` omite un commit del guion si no hay cambios, para poder repetir guiones en
  los reintentos.
- Las pruebas de integración de `run` son lentas en Windows (`test_run_us2.py`: 4 casos × 3
  intentos); la suite completa tarda unos 6 minutos.
- US3 (revisión): el revisor general vive en `etapas/revisar.py` (usa el puerto `Agente` con el rol
  `revisor`, sesión nueva y sin herramientas de escritura salvo `revision.json`). `revisar` valida
  con `dominio/veredicto.py` y `dominio/citas.py`, escribe `ronda-<n>/hallazgos.json` y comenta una
  vez por ronda con el marcador `<!-- fabrica:trabajo=<id> ronda=<n> -->`. `corregir` lee el último
  `hallazgos.json` vigente; si la evidencia de TDD no alcanza devuelve `Reintentar("corregir")`, que
  el orquestador cuenta como una ronda. `listo` exige gate verde en el SHA actual (`gate/<sha>.json`)
  y que ese SHA sea el revisado. `etapas/_comun.py` concentra `llamar_agente` (eventos y consumo).
- El doble de `claude` acepta una lista de guiones, uno por llamada (builder, revisor, corrección…).
- US4: `casos_uso.py` comparte con `run` el recorrido (`_recorrer`) y el resultado (`_resultado`).
  `rework` exige un trabajo bloqueado, guarda la respuesta, emite `desbloqueado` y retoma desde
  `bloqueo.etapa`; si el bloqueo fue en `construir` devuelve al builder todos sus intentos. Tras
  agotar `topes.rondas_correccion`, `rework` vuelve a bloquear (la ronda no se reinicia: depende de
  los `ronda-<n>/` en disco); hay que subir el tope en la config o resolverlo a mano.
- `status` lee solo los eventos (`aplicacion/proyecciones.py`), no `job.json`. `merged` sobre un PR
  abierto o cerrado sin merge informa y sale con 0 sin cambiar nada; el contrato de la CLI no fija
  ese código.
- La reanudación (T082) ya funcionaba desde US1: las pruebas de corte tras cada etapa y entre push
  y PR la fijan, sin cambios de código.
- US5: `tablero/servidor.py` (`ThreadingHTTPServer` en 127.0.0.1, solo GET, 405 en el resto) y
  `tablero/index.html` (JS sin build, solo recibe). `/api/eventos` y `/api/log/<id>` son SSE que
  siguen los archivos cada 0,5 s. Del log del agente (`stream-json`) solo se muestra el texto del
  asistente y el nombre de las herramientas; los eventos de sistema y de usuario se descartan
  porque pueden traer el prompt o el entorno, y se tapan los valores de variables sensibles
  (FR-041, FR-042). La página no se probó en un navegador: solo se comprobó su sintaxis con `node
  --check` y que no contenga formularios ni peticiones que escriban.
- US6: `arranque.registrar_etapa(nombre, fabrica)` agrega una etapa al registro; un nombre repetido
  (incluidas las del núcleo) es un error. Su docstring explica cómo agregar una etapa o una
  implementación de puerto. Las baterías de `tests/contract/contrato_*.py` ya eran reutilizables:
  `test_baterias_reutilizables.py` las corre contra implementaciones nuevas en memoria (almacén,
  bus, remoto, gate sin shell y un agente que interpreta el guion en proceso); esas pruebas
  pasaron desde que se escribieron.
