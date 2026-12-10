# Constitución de la Fábrica de PRs

## Core Principles

### I. El orquestador verifica, no confía

El resumen de un agente no es evidencia. El orquestador MUST decidir solo con evidencia
verificable: `git status`, `git log`, las casillas de `tasks.md`, el resultado del gate y las
citas comprobadas contra el código. Los controles deterministas (verificación del orquestador,
anti-debilitamiento de pruebas y validación de citas literales) forman parte del núcleo y MUST
ejecutarse siempre: una etapa nueva puede sumar controles, nunca saltearlos.

*Por qué:* un agente puede afirmar que terminó sin haberlo hecho; solo lo verificable cuenta.

### II. Agentes sin efectos externos

Los agentes MUST NOT hacer push, usar `gh` ni tocar servicios remotos. Push, PRs, comentarios y
etiquetas los hace únicamente el orquestador, a través del puerto `RepositorioRemoto`.

*Por qué:* todo efecto visible fuera de la máquina queda en código determinista y auditable.

### III. Revisor independiente sin contexto

El revisor MUST correr en una sesión nueva, sin el historial, los informes ni el razonamiento
del builder. Recibe solo el diff, la spec y los estándares; su rol es de solo lectura y tiene
prompt propio. Puede usar el mismo modelo que el builder: la independencia viene de no tener
contexto, no del modelo. Cada hallazgo MUST incluir citas literales verificadas y el contraste
con la spec fila por fila.

*Por qué:* un revisor que hereda el contexto del builder hereda también sus errores.

### IV. Sin supuestos: bloquear y preguntar

Si falta una definición, el agente MUST bloquearse con una pregunta concreta en lugar de
suponer; la persona responde con `rework`. Los reintentos tienen tope (3 por tarea, 2 rondas de
revisión); al agotarse, el trabajo MUST quedar bloqueado con su motivo.

*Por qué:* un supuesto equivocado cuesta más que una pregunta, y un bucle sin tope quema
créditos sin avanzar.

### V. TDD estricto, pruebas nunca debilitadas

- Todo cambio de comportamiento MUST seguir el ciclo rojo → verde → refactor, en commits
  separados: un commit **rojo** con pruebas nuevas o cambiadas que fallan; un commit **verde** con
  el código mínimo que las hace pasar; y, si hace falta, un commit **refactor** que no toca las
  pruebas y las mantiene en verde. Las correcciones de defectos siguen el mismo ciclo, con una
  prueba que reproduce el defecto.
- Un commit que cambia código de producción MUST ir precedido por su commit rojo. Solo quedan
  exentas las rutas declaradas como tales (configuración, estilos, documentación).
- La fábrica MUST rechazar pruebas debilitadas: `.skip`, `xit`, `.only`, `@Disabled`,
  `pytest.mark.skip` o el borrado de pruebas.
- Cada puerto MUST tener una batería de pruebas de contrato que toda implementación nueva tiene
  que pasar.
- El código de la propia fábrica sigue estas mismas reglas, también cuando se implementa a mano
  o con `speckit-implement`: los commits de la historia de Git muestran el ciclo.

*Por qué:* una prueba que no falló nunca no demuestra nada, una prueba apagada oculta el problema
en lugar de resolverlo, y el ciclo en commits separados lo hace verificable por el orquestador.

### VI. Estado en disco, reanudable e idempotente

El estado de cada trabajo MUST persistirse en disco (a través de `AlmacenEstado`) de modo que
un trabajo interrumpido se retome desde la última etapa completa. Repetir una operación MUST
NOT producir efectos duplicados (p. ej. comentarios repetidos en el PR).

*Por qué:* los trabajos son largos y se cortan; reanudar no debe costar ni ensuciar.

### VII. Las personas deciden

Las personas intervienen en tres momentos: aprobar la spec/tasks, aprobar el plan de bloques y
aprobar y hacer merge de cada PR. La fábrica MUST NOT aprobar ni hacer merge. Los PRs se abren
en borrador y MUST NOT apilarse: el bloque siguiente arranca desde la rama base después del
merge del anterior. Cualquier aprendizaje automático de reglas requiere aprobación humana.

*Por qué:* la responsabilidad sobre lo que entra al código es de las personas.

### VIII. Motor separado de la configuración

El repo `factory` contiene solo el motor genérico. Todo lo propio de un proyecto objetivo
(comandos del gate, áreas y rutas, rama base, prompts y estándares de agentes, checklists,
dependencias, modelos) MUST vivir en la carpeta `.fabrica/` de ese proyecto. El motor MUST NOT
contener referencias a un stack concreto (Angular, Maven, etc.). El gate MUST ejecutar los
comandos declarados en `.fabrica/`, los mismos que usa el CI del proyecto, y no reimplementarlos.

*Por qué:* así el motor sirve para cualquier proyecto y no repite el monolito acoplado de la
referencia.

### IX. Abierta a extensión, cerrada a modificación

- El núcleo define **contratos** (`Etapa`, `Agente`, `RepositorioRemoto`, `Gate`, `Revisor`,
  `Checklist`, `AlmacenEstado`) y MUST NOT depender de implementaciones concretas; estas se
  registran al arrancar.
- Agregar una etapa, un agente, un host de Git, un revisor, un checklist o una interfaz MUST
  hacerse agregando código, sin modificar el núcleo.
- El pipeline es una lista ordenada de etapas **declarada en configuración**, no fija en el
  código.
- Toda interfaz (CLI, tablero, futuras) MUST llamar a la capa de aplicación (casos de uso
  `run`, `status`, `rework`, `merged`…). La CLI no tiene lógica propia.
- Toda observación del proceso MUST salir de **eventos de dominio** publicados en un bus y
  guardados en un registro; ningún suscriptor lee el estado interno del orquestador.

*Por qué:* la fábrica va a crecer en etapas, interfaces e integraciones; cada una debe entrar
sin romper lo que ya funciona.

### X. Simplicidad

Cada contrato arranca con **una** implementación. Los mecanismos de plugins externos (entry
points), las abstracciones adicionales y las opciones de configuración se agregan cuando aparece
la segunda necesidad real, no antes. Ningún archivo del motor debe concentrar responsabilidades
de varias capas. Toda complejidad extra MUST justificarse en el plan.

*Por qué:* el principio IX define dónde se extiende; este evita construir extensiones que nadie
pidió.

## Restricciones técnicas y de seguridad

- **Lenguaje y distribución:** Python. La fábrica se instala como herramienta (`uv tool
  install` o `pipx` desde el repo) y se ejecuta desde el checkout del proyecto objetivo
  (p. ej. `fabrica run 001 US2`).
- **Modelos:** solo modelos de Claude. El modelo de cada rol (planificador, builder, revisor)
  MUST leerse de la configuración; ningún ID de modelo queda fijo en el código. El modelo más
  capaz va donde una decisión condiciona todo lo demás (planificador y revisor).
- **Consumo:** la fábrica MUST registrar tokens y costo por rol y por bloque.
- **Tablero:** escucha solo en `127.0.0.1`, es de solo lectura (no aprueba, no hace rework ni
  merge) y MUST NOT mostrar prompts ni variables de entorno.
- **Credenciales:** la restricción de herramientas de una CLI de agentes no aísla credenciales.
  El proceso de cada agente MUST correr sin las credenciales del host de código ni
  herramientas de publicación, y el token de GitHub tiene permisos mínimos. Ejecutar los agentes
  en un contenedor es opcional y puede agregarse sin modificar el núcleo. Ningún secreto se
  escribe en el estado, los eventos ni los logs de la fábrica.

## Flujo de desarrollo

- Cada cambio de la fábrica parte de una spec de Spec Kit (spec → plan → tasks) aprobada por una
  persona.
- La primera versión (`001-nucleo`) se implementa a mano con un agente. Cuando el núcleo
  funcione, la fábrica implementa sus propias specs siguientes con su propio `.fabrica/` y gate
  de Python.
- Todo PR MUST pasar el gate (lint, tipos y pruebas declarados en `.fabrica/`) y el CI, que
  ejecuta los mismos comandos.
- Los PRs son pequeños y revisables (orientativo: 300–500 líneas de cambio).
- Lo propio de la referencia ProRoute (Maven, Helm, Azure DevOps, Jira, sus checklists) MUST NOT
  entrar al motor.

## Governance

Esta constitución prevalece sobre cualquier otra práctica de la fábrica. Cada plan MUST incluir
una verificación de cumplimiento (Constitution Check) y cada revisión de PR MUST comprobar que el
cambio respeta los principios; una desviación solo se acepta justificada por escrito en el plan.

Las enmiendas se proponen con `speckit-constitution`, quedan registradas en Git y requieren
aprobación humana. El versionado sigue SemVer: MAJOR al quitar o redefinir un principio, MINOR
al agregar un principio o sección o ampliar una guía de forma material, PATCH para aclaraciones y
redacción. `docs/contexto.md` guarda el contexto y las decisiones que originan estos principios.

**Version**: 1.1.0 | **Ratified**: 2026-12-10 | **Last Amended**: 2026-12-10
