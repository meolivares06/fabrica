# Feature Specification: Núcleo de la Fábrica de PRs (MVP)

**Feature Branch**: `001-nucleo`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "001-nucleo: núcleo (MVP) de la Fábrica de PRs, según docs/contexto.md y
la constitución v1.0.0. Pensado desde el principio para su primer proyecto objetivo, una aplicación
Angular, sin acoplar el motor a Angular. Alcance: leer y validar un tasks.md aprobado; bloques por
historia; worktree y rama por bloque; abstracción de agente; builder; verificación del orquestador;
gate declarado en .fabrica/; PR en borrador; revisor único sin contexto; corrección con prueba;
estado reanudable; comandos run, status, rework, merged; contratos, pipeline declarado y bus de
eventos; tablero HTML mínimo. Fuera de alcance: planificador (002), dependencias y --area (003),
tablero completo (004), aprendizaje (005)."

## Contexto

La fábrica toma una historia de un `tasks.md` aprobado (Spec Kit) y la lleva hasta un PR en
borrador, revisado y listo para que una persona lo apruebe. Los agentes de IA implementan y
revisan; el orquestador verifica todo con evidencia y es el único que publica.

Su primer proyecto objetivo es una aplicación **Angular** (pruebas unitarias, lint, e2e con
Playwright, dependencias npm). Todo lo propio de ese stack se declara en la carpeta `.fabrica/`
del proyecto: el motor no sabe qué es Angular (constitución VIII). Esta spec usa Angular como
caso de referencia para comprobar que la configuración alcanza.

**Actores**

- **Persona operadora**: corre la fábrica desde el checkout del proyecto, aprueba el plan,
  responde bloqueos y hace merge de los PRs.
- **Builder**: agente que implementa las tareas de un bloque.
- **Revisor**: agente sin contexto previo que revisa el PR contra la spec y los estándares.
- **Orquestador**: la fábrica; verifica, ejecuta el gate y publica.

## Clarifications

### Session 2026-12-10

- Q: ¿Cómo trata la fábrica las fases de `tasks.md` sin historia (Setup, Foundational)? → A: Cada
  fase sin historia es una unidad propia que se corre como una historia (`run 001 setup`), con su
  bloque y su PR.
- Q: ¿Qué niveles de severidad usan los hallazgos y cuáles bloquean? → A: P1 (defecto grave o
  incumple la spec) y P2 (defecto menor o incumple un estándar) bloquean; P3 (sugerencia o
  pregunta) no bloquea.
- Q: ¿La fábrica corre el gate sobre la rama base limpia antes del builder? → A: Sí; si falla,
  bloquea antes del builder con el diagnóstico.
- Q: ¿Qué disciplina de pruebas sigue el builder? → A: TDD estricto rojo → verde → refactor: cada
  cambio de comportamiento llega con un commit de prueba que falla y otro que la hace pasar; el
  orquestador lo comprueba commit por commit.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Llevar una historia hasta un PR en borrador con gate en verde (Priority: P1)

La persona corre `fabrica run <spec> <unidad>` en el checkout del proyecto Angular. La fábrica
lee y valida `tasks.md` y arma el plan de la historia: un bloque con sus tareas pendientes. Lo
muestra y espera la aprobación de la persona. Con el plan aprobado, crea un worktree y una rama
desde la rama base y prepara el entorno con los comandos declarados (instalar dependencias,
comprobar que el navegador de las pruebas e2e arranca). Después llama al builder. Al terminar,
verifica el trabajo, corre el gate, hace push y abre un PR en borrador.

**Why this priority**: es el recorrido mínimo que entrega valor. Sin él no hay fábrica.

**Independent Test**: en un repo Angular de prueba, con un `tasks.md` de una historia chica y un
`.fabrica/` válido, `run` termina con un PR en borrador cuya rama pasa los comandos del gate y
cuyas casillas de `tasks.md` están marcadas solo para las tareas hechas.

**Acceptance Scenarios**:

1. **Given** un `tasks.md` aprobado y un `.fabrica/` válido, **When** la persona corre `run` para
   una historia, **Then** la fábrica muestra el plan (tareas del bloque, rama y comandos del
   gate) y no crea rama ni llama al agente hasta que la persona lo aprueba.
2. **Given** un plan aprobado, **When** la fábrica prepara el bloque, **Then** crea un worktree y
   una rama nueva desde la rama base actualizada y ejecuta los comandos de preparación antes del
   builder; si alguno falla, bloquea antes de llamar al builder y guarda el diagnóstico. Después
   corre el gate sobre la base limpia; si falla, bloquea sin llamar al builder.
3. **Given** que el builder terminó, **When** el orquestador verifica, **Then** comprueba con
   evidencia (estado del repositorio, commits nuevos, casillas de `tasks.md`) que cada tarea del
   bloque está hecha y que no hay cambios sin commit ni fuera del worktree.
4. **Given** la verificación aprobada, **When** corre el gate, **Then** ejecuta en orden los
   comandos declarados en `.fabrica/` (p. ej. lint, pruebas unitarias, e2e) y guarda la salida
   de cada uno.
5. **Given** un gate fallido, **When** quedan intentos, **Then** devuelve el diagnóstico al
   builder y repite; al tercer intento fallido, bloquea con el motivo.
6. **Given** gate en verde y worktree limpio, **When** publica, **Then** hace push de la rama y
   abre un PR en borrador contra la rama base, con las tareas del bloque en la descripción.

---

### User Story 2 - Rechazar pruebas debilitadas y trabajo no verificable (Priority: P1)

El orquestador no confía en el resumen del builder. Rechaza el bloque si se desactivaron,
enfocaron o borraron pruebas, si una tarea marcada no tiene cambios que la respalden o si el
builder tocó algo fuera del alcance permitido.

**Why this priority**: es el control que hace confiable la salida de un agente (constitución I y
V). Sin él, un PR verde no prueba nada.

**Independent Test**: con un builder simulado que agrega `xit(`, `fdescribe(`, `test.skip(` de
Playwright o borra un `*.spec.ts`, la fábrica rechaza el bloque y nombra el archivo y la línea.

**Acceptance Scenarios**:

1. **Given** un diff que agrega un marcador de prueba desactivada o enfocada declarado en
   `.fabrica/` (para Angular: `.skip`, `.only`, `xit`, `xdescribe`, `fit`, `fdescribe`,
   `test.fixme`), **When** el orquestador verifica, **Then** rechaza el bloque citando archivo,
   línea y marcador, y lo devuelve al builder como intento fallido.
2. **Given** un diff que borra o vacía un archivo de prueba existente, **When** verifica,
   **Then** lo rechaza del mismo modo.
3. **Given** una tarea marcada `[X]` sin commits que la respalden, **When** verifica, **Then**
   rechaza el bloque y desmarca la casilla en el reintento.
4. **Given** un `.fabrica/` que no declara patrones de archivos de prueba ni marcadores de
   debilitamiento, **When** la persona corre `run`, **Then** la fábrica se niega a empezar y
   explica qué falta.
5. **Given** un commit que cambia código de producción sin un commit rojo previo en el bloque,
   **When** el orquestador verifica, **Then** rechaza el intento citando el commit.
6. **Given** un commit rojo cuyas pruebas nuevas ya pasan, o un refactor que cambia pruebas,
   **When** el orquestador corre las pruebas puntuales commit por commit, **Then** rechaza el
   intento citando el commit y la prueba.

---

### User Story 3 - Revisión independiente con hallazgos verificados y corrección con prueba (Priority: P1)

Con el PR abierto, la fábrica lanza un revisor en una sesión nueva, sin el historial del builder.
Recibe el diff, la spec de la historia y los estándares del proyecto. El revisor escribe sus
hallazgos con citas literales y el contraste con la spec, requisito por requisito. El
orquestador valida las citas, decide el veredicto y publica un comentario en el PR. Si hay
hallazgos que bloquean, el builder los corrige: primero un commit con una prueba que falla y
después uno con el arreglo. Luego corre una ronda incremental. Sin hallazgos que bloqueen, el PR
pasa a listo para revisión humana.

**Why this priority**: es la última red antes de la persona (constitución III). Junto con las
historias 1 y 2 completa el recorrido del MVP.

**Independent Test**: con un bloque que incumple a propósito un requisito de la spec, el revisor
registra un hallazgo con cita verificable. La corrección llega en dos commits: el primero falla
el gate y el segundo lo pasa. El PR termina listo para revisión.

**Acceptance Scenarios**:

1. **Given** un PR abierto, **When** arranca la revisión, **Then** el revisor corre en una sesión
   nueva, sin acceso al historial, los informes ni el razonamiento del builder, y en modo solo
   lectura.
2. **Given** un informe del revisor, **When** el orquestador lo valida, **Then** comprueba que
   cada cita aparece literal en el archivo y las líneas indicadas, y que hay una fila de
   contraste por cada requisito (`FR-`, `SC-`) que citan la historia y sus tareas. Si falla, pide
   una corrección en la misma sesión; si vuelve a fallar, bloquea.
3. **Given** que el revisor modificó el worktree, **When** el orquestador lo detecta, **Then**
   bloquea y conserva los cambios para inspección.
4. **Given** hallazgos que bloquean, **When** el builder corrige un defecto de comportamiento,
   **Then** el orquestador comprueba que hay un commit con una prueba que falla con el código
   anterior y otro con el arreglo que la hace pasar.
5. **Given** dos rondas de corrección sin resolver los hallazgos que bloquean, **When** termina
   la segunda, **Then** el trabajo queda bloqueado con la lista de hallazgos abiertos.
6. **Given** que no quedan hallazgos que bloquean y el gate pasa en el commit actual, **When**
   cierra la revisión, **Then** el orquestador marca el PR como listo para revisión, sin aprobar
   ni hacer merge.

---

### User Story 4 - Retomar, responder bloqueos y cerrar tras el merge (Priority: P2)

Un trabajo puede cortarse (máquina apagada, error de red, límite del agente) o quedar bloqueado
con una pregunta. La persona consulta `fabrica status`, responde con
`fabrica rework <id> "<respuesta>"` y, cuando hace merge del PR, avisa con `fabrica merged <id>`.
Al retomar, la fábrica sigue desde la última etapa completa y no duplica comentarios ni PRs.

**Why this priority**: sin reanudación, cada corte cuesta un bloque entero; pero el recorrido
feliz (P1) ya entrega valor sin esto.

**Independent Test**: interrumpir `run` en cada etapa y volver a correrlo. El trabajo termina
igual, con un solo PR y un solo comentario por ronda.

**Acceptance Scenarios**:

1. **Given** un trabajo interrumpido, **When** la persona vuelve a correr `run` o `rework`,
   **Then** la fábrica retoma desde la última etapa completa registrada, sin repetir las ya
   hechas ni volver a publicar lo publicado.
2. **Given** un agente que se bloquea con una pregunta, **When** la persona corre `rework` con la
   respuesta, **Then** la fábrica la guarda en el trabajo, se la entrega al agente y continúa
   desde la etapa bloqueada.
3. **Given** una publicación fallida en el host de código, **When** la persona corre `rework`,
   **Then** reintenta solo la publicación pendiente si el commit no cambió.
4. **Given** un PR, **When** la persona corre `merged <id>`, **Then** la fábrica comprueba en el
   host que el PR está realmente mergeado; si lo está, marca el bloque como mergeado y libera el
   worktree; si no, lo informa y no cambia nada.
5. **Given** cualquier estado, **When** la persona corre `status`, **Then** ve cada trabajo con
   su historia, bloque, etapa actual, intento o ronda, enlace al PR y, si está bloqueado, el
   motivo o la pregunta pendiente.

---

### User Story 5 - Seguir el trabajo en un tablero en vivo (Priority: P2)

La persona corre `fabrica board` y abre una página local que muestra los trabajos, sus bloques,
la secuencia de etapas con la actual resaltada y el log en vivo del agente o comando en curso.

**Why this priority**: hace falta para seguir el piloto sin abrir carpetas (D-12), pero `status`
cubre lo mínimo.

**Independent Test**: con un trabajo en ejecución, el tablero muestra la etapa actual y las
líneas nuevas del log sin recargar la página.

**Acceptance Scenarios**:

1. **Given** un trabajo en curso, **When** la persona abre el tablero, **Then** ve la lista de
   trabajos y bloques, el estado de cada etapa (pendiente, en curso, ok, fallida, bloqueada) con
   intento o ronda y duración, el rol y modelo del agente en curso y el log en vivo.
2. **Given** un trabajo bloqueado, **When** la persona lo mira en el tablero, **Then** ve el
   motivo o la pregunta pendiente.
3. **Given** el tablero abierto, **When** alguien intenta aprobar, hacer rework o merge desde él,
   **Then** no hay forma de hacerlo: es de solo lectura.
4. **Given** el tablero en marcha, **When** se intenta acceder desde otra máquina, **Then** no
   responde: solo escucha en la máquina local.

---

### User Story 6 - Extender la fábrica sin tocar el núcleo (Priority: P3)

Quien mantiene la fábrica agrega una etapa nueva al recorrido (p. ej. «capturas de pantalla»)
declarándola en `.fabrica/` y registrando su implementación, sin modificar el núcleo. Esa etapa
recibe el contexto del trabajo, devuelve `ok`, `reintentar` o `bloquear` con motivo, y aparece en
`status` y en el tablero por los eventos que emite.

**Why this priority**: es la base de la escalabilidad (constitución IX), pero el MVP funciona sin
etapas nuevas.

**Independent Test**: una etapa de prueba registrada fuera del núcleo y declarada en el pipeline
corre en su lugar, sus resultados cambian el flujo y aparece en el tablero, sin cambios en el
código del núcleo.

**Acceptance Scenarios**:

1. **Given** un pipeline declarado en `.fabrica/` con una etapa adicional registrada, **When**
   corre un trabajo, **Then** la etapa se ejecuta en el orden declarado.
2. **Given** un pipeline que omite o reordena una etapa con controles obligatorios
   (verificación del orquestador, anti-debilitamiento, validación de citas), **When** la persona
   corre `run`, **Then** la fábrica se niega a empezar y explica qué control falta.
3. **Given** una implementación nueva de un puerto (agente, host de código, almacén de estado),
   **When** se ejecuta la batería de contrato de ese puerto, **Then** debe pasarla igual que la
   implementación inicial.

### Edge Cases

- `tasks.md` mal formado, sin la unidad pedida o con todas sus tareas ya marcadas: la fábrica
  lo informa sin crear trabajo.
- Se pide `run 001 US1` con tareas pendientes de Setup o Foundational en la rama base: se niega e
  indica qué fase correr primero.
- Ya existe un trabajo activo o un PR sin mergear para esa historia: `run` retoma ese trabajo en
  lugar de crear otro.
- La rama base avanzó mientras el bloque estaba en curso: la fábrica no reescribe historia
  publicada; si el host marca conflicto, bloquea con el motivo.
- El builder deja cambios sin commit o crea archivos fuera del worktree: la verificación falla.
- El agente agota su límite de uso o devuelve un error: se registra como intento fallido y el
  trabajo es reanudable.
- El gate se cuelga (p. ej. un navegador e2e que no termina): cada comando tiene un tiempo
  máximo configurable y al superarlo cuenta como fallido.
- Cambia `package.json` o su lockfile durante el bloque: la preparación se repite antes del
  siguiente intento del builder.
- El revisor cita líneas que no existen o texto parafraseado: el informe se rechaza.
- El host de código no está disponible o el token no tiene permisos: bloquea sin anunciar éxito.
- `merged` sobre un PR cerrado sin merge: lo informa y deja el trabajo como estaba.
- Dos `run` simultáneos sobre el mismo trabajo en la misma máquina: el segundo se niega a correr.
- `.fabrica/` inválido (campo desconocido, comando vacío, modelo sin declarar): error claro antes
  de crear rama o llamar a un agente.

## Requirements *(mandatory)*

### Functional Requirements

**Configuración del proyecto (`.fabrica/`)**

- **FR-001**: La fábrica MUST ejecutarse desde el checkout del proyecto objetivo y leer su
  configuración de la carpeta `.fabrica/`: rama base, comandos de preparación, comandos del gate
  (con tiempo máximo por comando), patrones de archivos de prueba, marcadores de pruebas
  debilitadas, comando para correr pruebas puntuales por archivo, rutas exentas de TDD (p. ej.
  configuración, estilos, documentación), prompts y estándares por rol, modelo por rol y pipeline
  de etapas.
- **FR-002**: La fábrica MUST validar `.fabrica/` antes de cualquier efecto (rama, agente, red) y
  rechazar configuraciones incompletas o inválidas con un mensaje que indique el campo.
- **FR-003**: El motor MUST NOT contener valores propios de un stack (comandos, extensiones,
  marcadores); todo eso sale de `.fabrica/`. La fábrica MUST incluir un `.fabrica/` de ejemplo
  para un proyecto Angular con pruebas unitarias, lint y e2e con Playwright.
- **FR-004**: El estado de los trabajos MUST guardarse dentro de `.fabrica/` en una ubicación
  ignorada por el control de versiones.

**Lectura del `tasks.md` y plan**

- **FR-005**: La fábrica MUST leer el `tasks.md` de la spec indicada, identificar las tareas de
  la unidad pedida y su estado `[ ]`/`[X]`, y rechazar un archivo que no pueda interpretar
  indicando la línea. Una **unidad** es una historia (por su etiqueta, p. ej. `US1`) o una fase
  sin historia (p. ej. Setup, Foundational), que se nombra por su fase (`run 001 setup`).
- **FR-006**: En el MVP el plan de una unidad MUST ser un único bloque con todas sus tareas
  pendientes, en el orden de `tasks.md`.
- **FR-006a**: `run` MUST negarse a empezar una unidad mientras alguna fase sin historia anterior
  a ella en `tasks.md` tenga tareas pendientes en la rama base, e indicar cuál.
- **FR-007**: La fábrica MUST mostrar el plan y esperar la aprobación explícita de la persona
  antes de crear ramas o llamar agentes, y MUST registrar la aprobación en el estado.

**Ejecución del bloque**

- **FR-008**: Para cada bloque, la fábrica MUST crear un worktree y una rama nueva desde la rama
  base actualizada del remoto, con un nombre que identifique spec, unidad y bloque.
- **FR-009**: Antes del builder, la fábrica MUST ejecutar en el worktree los comandos de
  preparación declarados (para Angular: instalar dependencias y comprobar que el navegador e2e
  arranca). Si alguno falla, MUST bloquear antes de llamar al builder y guardar el diagnóstico.
  La preparación se reutiliza mientras no cambien los archivos que la condicionan, declarados en
  `.fabrica/`.
- **FR-009a**: Después de la preparación y antes del builder, la fábrica MUST correr el gate sobre
  la rama base limpia. Si falla, MUST bloquear con el diagnóstico sin llamar al builder. El
  resultado se reutiliza mientras no cambie el commit de la base.
- **FR-010**: El builder MUST recibir las tareas del bloque, las secciones de la spec que las
  definen, el plan técnico y los estándares del proyecto, y MUST trabajar solo en el worktree.
  Marca las casillas de las tareas que completa.
- **FR-010a**: El builder MUST seguir TDD estricto (rojo → verde → refactor) para todo cambio de
  comportamiento: (1) un commit **rojo** que agrega o cambia pruebas, que fallan; (2) un commit
  **verde** con el código mínimo que las hace pasar; (3) opcionalmente, un commit **refactor**
  que no cambia pruebas y las mantiene en verde. Un commit que cambia código de producción fuera
  de las rutas exentas MUST ir precedido en el bloque por su commit rojo.
- **FR-011**: Ningún agente MUST tener acceso a push, a la CLI del host de código ni a otros
  efectos externos. Solo el orquestador publica.
- **FR-012**: Si a un agente le falta una definición, MUST poder declararse bloqueado con una
  pregunta concreta; la fábrica MUST registrar la pregunta y detener el trabajo hasta `rework`.

**Verificación del orquestador**

- **FR-013**: Tras cada intento del builder, el orquestador MUST verificar con evidencia del
  repositorio: worktree limpio, commits nuevos sobre el punto de partida, cada tarea marcada con
  cambios que la respalden y ninguna casilla marcada fuera del bloque.
- **FR-014**: El orquestador MUST rechazar el intento si el diff agrega un marcador de prueba
  debilitada declarado en `.fabrica/`, o borra o vacía un archivo que coincide con los patrones de
  prueba, citando archivo y línea.
- **FR-014a**: El orquestador MUST verificar el ciclo TDD commit por commit, corriendo las pruebas
  puntuales de cada par: en el commit rojo las pruebas nuevas o cambiadas MUST fallar, y en el
  commit verde (y en el refactor, si existe) MUST pasar. MUST rechazar el intento si una prueba
  ya pasaba en su commit rojo, si falta el commit rojo de un cambio de producción o si un
  refactor cambia pruebas, citando el commit.
- **FR-015**: La verificación, el control anti-debilitamiento y la verificación TDD MUST
  ejecutarse siempre; la fábrica MUST negarse a correr un pipeline que los omita.

**Gate**

- **FR-016**: El gate MUST ejecutar en orden los comandos declarados en `.fabrica/`, en el
  worktree, y guardar la salida y el código de salida de cada uno. Un comando que supera su
  tiempo máximo cuenta como fallido.
- **FR-017**: Si el gate o la verificación fallan, la fábrica MUST devolver el diagnóstico al
  builder, hasta 3 intentos por bloque; después MUST bloquear con el motivo.

**Publicación**

- **FR-018**: Con gate en verde, la fábrica MUST hacer push de la rama y abrir un PR en borrador
  contra la rama base, con título y descripción que listen las tareas del bloque.
- **FR-019**: La fábrica MUST NOT aprobar ni hacer merge de PRs. Los PRs MUST NOT apilarse: la
  rama de un bloque siempre parte de la rama base.

**Revisión**

- **FR-020**: El revisor MUST correr en una sesión nueva, sin el historial ni los informes del
  builder, con acceso de solo lectura, y recibir el diff, la spec de la historia, el plan y los
  estándares.
- **FR-021**: El revisor MUST producir hallazgos estructurados en `hallazgos.json` (ID,
  severidad, estado, ubicación, cita literal, descripción, qué se espera, ronda y commit
  revisado) y una tabla de contraste con una fila por requisito que citan la historia y sus
  tareas (`cumple` con su prueba o evidencia, `no cumple` con su hallazgo, `no aplica` con
  motivo).
- **FR-022**: El orquestador MUST validar cada cita contra el archivo y las líneas indicadas, y
  la completitud del contraste. Si el informe es inválido, MUST pedir una corrección en la misma
  sesión una vez; si sigue inválido, MUST bloquear.
- **FR-023**: El veredicto MUST decidirlo el orquestador según la severidad de los hallazgos
  abiertos, no el revisor. Severidades: **P1** (defecto grave o incumple la spec) y **P2**
  (defecto menor o incumple un estándar) bloquean; **P3** (sugerencia o pregunta) queda
  registrado sin bloquear. El orquestador MUST rechazar un hallazgo con otra severidad.
- **FR-024**: Si el revisor modifica el worktree, la fábrica MUST bloquear y conservar los
  cambios.
- **FR-025**: La fábrica MUST publicar en el PR un comentario por ronda con los hallazgos y el
  contraste, sin duplicarlo al reintentar.

**Corrección**

- **FR-026**: Para cada hallazgo de comportamiento que bloquea, el builder MUST seguir el mismo
  ciclo de FR-010a (commit rojo con la prueba que reproduce el defecto y commit verde con el
  arreglo), y el orquestador MUST verificarlo como en FR-014a. Un hallazgo que no es de comportamiento (p. ej. documentación o
  nombres) puede corregirse en un solo commit; el revisor lo marca así en el hallazgo.
- **FR-027**: Tras cada corrección, la fábrica MUST correr verificación y gate, publicar los
  commits y lanzar una ronda incremental que verifique los hallazgos abiertos y revise solo lo que
  cambió. El tope es de 2 rondas de corrección; después MUST bloquear.
- **FR-028**: Sin hallazgos abiertos que bloqueen y con gate verde en el commit actual del PR, la
  fábrica MUST marcar el PR como listo para revisión humana.

**Estado, comandos e idempotencia**

- **FR-029**: La fábrica MUST persistir el estado de cada trabajo en disco tras cada etapa, de
  modo que `run` o `rework` lo retomen desde la última etapa completa.
- **FR-030**: Las publicaciones (push, PR, comentarios, cambio a listo) MUST ser idempotentes: un
  reintento no crea PRs ni comentarios duplicados.
- **FR-031**: La fábrica MUST ofrecer los comandos `run <spec> <unidad>`, `status`,
  `rework <id> ["<respuesta>"]`, `merged <id>` y `board`. La CLI MUST NOT tener lógica propia:
  traduce argumentos a casos de uso de la capa de aplicación.
- **FR-032**: `merged` MUST verificar en el host de código que el PR está mergeado antes de
  marcar el bloque y liberar su worktree.
- **FR-033**: La fábrica MUST impedir dos ejecuciones simultáneas sobre el mismo trabajo en la
  misma máquina.

**Agentes y modelos**

- **FR-034**: El modelo de cada rol (builder, revisor; planificador reservado para 002) MUST
  leerse de la configuración y poder sobrescribirse por variable de entorno
  (`FABRICA_BUILDER_MODEL`, `FABRICA_REVIEWER_MODEL`, `FABRICA_PLANNER_MODEL`); ningún ID de
  modelo queda fijo en el código.
- **FR-035**: La fábrica MUST registrar, por cada ejecución de agente, rol, modelo, bloque,
  tokens, costo y duración.

**Extensión y eventos**

- **FR-036**: El núcleo MUST definir contratos para etapa, agente, host de código, gate, revisor,
  checklist y almacén de estado, con una implementación inicial de cada uno, y MUST NOT depender
  de las implementaciones concretas.
- **FR-037**: El pipeline MUST declararse en `.fabrica/` como lista ordenada de etapas
  registradas. Cada etapa devuelve `ok`, `reintentar` o `bloquear` con motivo.
- **FR-038**: Cada contrato MUST tener una batería de pruebas de contrato reutilizable por
  implementaciones nuevas.
- **FR-039**: El orquestador MUST publicar eventos de dominio (trabajo creado, etapa iniciada,
  etapa terminada, PR abierto, hallazgo registrado, bloqueado, desbloqueado, mergeado) en un bus y
  guardarlos en un registro por trabajo. `status` y el tablero MUST construirse a partir de esos
  eventos y de los logs, no del estado interno del orquestador.

**Tablero**

- **FR-040**: `fabrica board` MUST servir una página local de solo lectura, que escuche solo en
  la interfaz local (puerto configurable, por defecto 8765) y muestre trabajos, bloques, etapas
  con estado, intento o ronda y duración, el agente en curso (rol y modelo), el log en vivo y el
  motivo de bloqueo.
- **FR-041**: El tablero MUST NOT ofrecer acciones (aprobar, rework, merge) ni mostrar prompts o
  variables de entorno.

**Seguridad**

- **FR-042**: La fábrica MUST NOT escribir secretos (tokens, variables de entorno sensibles) en
  el estado, los eventos, los comentarios ni sus propios logs.
- **FR-043**: Los agentes MUST ejecutarse sin las credenciales del host de código ni herramientas
  de publicación en su proceso. El MVP no usa contenedores; el aislamiento en contenedor queda
  como mejora opcional futura, que entra por el contrato de agente sin modificar el núcleo.

### Key Entities

- **Configuración del proyecto**: lo declarado en `.fabrica/` (rama base, preparación, gate,
  patrones de prueba y marcadores, prompts, estándares, modelos, pipeline).
- **Unidad**: lo que corre `run`: una historia (tareas con la misma etiqueta de historia) o una
  fase sin historia de `tasks.md`, con su estado.
- **Plan**: bloques de una unidad (en el MVP, uno) con su aprobación humana.
- **Bloque**: tareas que se entregan en un PR; tiene rama, worktree y estado (pendiente, en
  curso, listo, mergeado, bloqueado).
- **Trabajo**: ejecución de un bloque; tiene ID, etapa actual, intentos, rondas, respuestas de
  `rework`, PR asociado y marcadores de publicaciones hechas.
- **Etapa**: paso del pipeline con su resultado (`ok`, `reintentar`, `bloquear`), duración e
  intento.
- **Hallazgo**: observación del revisor con ID, severidad, estado, ubicación, cita literal,
  ronda, commit y si exige corrección con prueba.
- **Evento de dominio**: hecho fechado del proceso, asociado a un trabajo; fuente de `status` y
  del tablero.
- **Registro de consumo**: por ejecución de agente, rol, modelo, tokens, costo y duración.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: En el piloto, una historia chica (≤ 5 tareas y ≤ 300 líneas de cambio) del proyecto Angular llega de `tasks.md` a un PR
  listo para revisión humana con intervención de la persona solo para aprobar el plan, responder
  bloqueos y hacer merge.
- **SC-002**: El 100 % de los casos de una batería de pruebas debilitadas (desactivadas,
  enfocadas, borradas o vaciadas, en pruebas unitarias y e2e) se rechazan antes de publicar.
- **SC-003**: Ningún hallazgo con una cita que no aparece literal en el código llega al PR.
- **SC-004**: Un trabajo interrumpido en cualquier etapa termina al retomarlo con exactamente un
  PR y un comentario por ronda de revisión.
- **SC-005**: Ningún PR de la fábrica se abre con el gate en rojo, y ninguno se aprueba ni se
  mergea por la fábrica.
- **SC-006**: Una línea nueva del log aparece en el tablero en menos de 3 segundos.
- **SC-007**: El 100 % de las ejecuciones de agentes tienen registrados rol, modelo, tokens y
  costo.
- **SC-008**: Una etapa nueva se agrega al pipeline sin modificar ningún archivo del núcleo.
- **SC-009**: Pasar a un proyecto con otro stack requiere cambiar solo `.fabrica/`, no el motor.
- **SC-010**: El 100 % de los commits de la fábrica que cambian código de producción fuera de las
  rutas exentas tienen antes un commit rojo verificado, y un ciclo TDD inválido (prueba que ya
  pasaba, rojo faltante, refactor que cambia pruebas) nunca llega al PR.

## Assumptions

- El proyecto Angular ya tiene lint, pruebas unitarias, e2e con Playwright y un comando que los
  agrupa (p. ej. `npm run verify`), preparados a mano en la fase 2; el gate y el CI usan esos
  mismos comandos.
- El host de código del MVP es GitHub; el agente del MVP es Claude Code. Ambos entran por sus
  contratos.
- Unidades de a una por proyecto y por máquina; no hay coordinación entre máquinas.
- Una historia del piloto cabe en un PR revisable; el corte por tamaño llega en 002.
- La aprobación del plan se pide en la terminal al correr `run`, o con una opción explícita para
  uso no interactivo.
- El builder ejecuta pruebas puntuales; las suites completas quedan para el gate.
- Fuera de alcance: planificador y validación de propuestas (002), dependencias entre tareas o
  historias, `--area` y bloques que esperan aprobación (003), tablero completo, `--verbose` y
  reportes de consumo (004), aprendizaje (005), checklists específicos (seguridad, pantallas),
  sistema de plugins externos.
