# Contexto y decisiones — Fábrica de PRs

> Documento de traspaso entre sesiones. Resume lo decidido hasta ahora y dónde retomar.
> Última actualización: 2026-12-10.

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

## Principios a conservar de la referencia

- **El orquestador verifica, no confía.** El resumen de un agente no es evidencia. Lo son `git status`, `git log`, las casillas de `tasks.md` y el gate.
- **Agentes sin efectos externos.** Sin push ni `gh`. Push, PR, comentarios y etiquetas los hace el orquestador.
- **Revisor independiente:** sesión nueva, otro modelo (idealmente otro proveedor), solo lectura.
- **Contra pruebas debilitadas:** rechazar `.skip`, `xit`, `.only`, `@Disabled` o el borrado de pruebas.
- **Citas literales verificadas** en hallazgos y pares prueba↔implementación.
- **Sin supuestos:** si falta una definición, el agente se bloquea con una pregunta concreta y la persona responde con `rework`.
- **Reintentos con tope** (3 por tarea, 2 vueltas de revisión) y después se bloquea.
- **Corrección con prueba:** un commit con la prueba, que falla, y otro con el arreglo, que pasa.
- **Estado en disco, reanudable e idempotente** (sin comentarios duplicados en el PR).
- **PRs sin apilar:** el bloque siguiente arranca desde la rama base después del merge del anterior.
- **Personas en tres momentos:** aprobar la spec/tasks, aprobar el plan de bloques y aprobar y hacer merge de cada PR. La fábrica nunca aprueba ni hace merge.

## Qué NO copiar de la referencia

- Lo propio de ProRoute: Maven/Java, Helm, Azure DevOps, Jira, outbox, checklists de Logística y UI-07.
- Dos recorridos conviviendo (clásico y simple): elegir uno.
- El gate que duplica el CI a mano: mejor que el gate **ejecute los comandos declarados** en `.fabrica/` y que el CI use los mismos (p. ej. `npm run verify`).
- El aprendizaje continuo que aprueba reglas sin revisión humana. Si se hace, que sea al final y con aprobación humana.
- El planificador con el modelo más barato: decidir el modelo con datos del piloto.

## Riesgos a tener presentes

- La restricción de herramientas de una CLI de agentes no aísla credenciales: usar un contenedor y un token de GitHub con permisos mínimos.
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
- `002-plan-de-bloques`: planificador, validación de la propuesta, aprobación humana y cortes por tamaño (300–500 líneas).
- `003-dependencias-y-areas`: dependencias entre tareas/historias, `--area`, bloques que esperan aprobación.
- `004-observabilidad`: tablero, `--verbose`, consumo de créditos y tiempo.
- `005-aprendizaje` (opcional, al final).

## Decisiones abiertas

- [ ] CLI de agentes: Claude Code, Copilot CLI u otra.
- [ ] Modelos: builder, revisor (otro proveedor) y planificador.
- [ ] Nombre y visibilidad del repo de GitHub (público o privado).
- [ ] Rama base de los PR del proyecto Angular (`main` o `develop`).
- [ ] Dónde vive el repo del proyecto Angular (repo propio, recomendado).
- [ ] Formato de `.fabrica/` (YAML o TOML) y su esquema mínimo.

## Próximo paso

Redactar juntos la descripción para `speckit-specify` de **`001-nucleo`**, a partir de este documento y de la referencia. Antes de eso hay que correr `speckit-constitution` en `factory/`.
