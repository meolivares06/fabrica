# Complemento para el builder (proyecto Angular)

- Componentes standalone, `ChangeDetectionStrategy.OnPush` y señales para el estado local.
- Pruebas unitarias junto al código (`*.spec.ts`); flujos de usuario en `e2e/`.
- Antes de cerrar una tarea corre `npm run lint` y las pruebas del archivo que tocaste.

## Trailers de commit

`TDD: rojo|verde|refactor` y `Co-Authored-By` van juntos en el último párrafo, sin línea en
blanco entre ellos y con `TDD:` primero. Si los separas con una línea en blanco, git no reconoce
`TDD:` como trailer y la verificación rechaza el commit:

```text
feat: algo (T012)

TDD: verde
Co-Authored-By: ...
```
