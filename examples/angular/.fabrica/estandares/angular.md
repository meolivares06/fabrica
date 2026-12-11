# Estándares de Angular

- Usa las APIs de la versión instalada en `package.json`; no mezcles estilos (NgModule vs standalone).
- Sin `x/f`-`it`/`describe`, `.skip`/`.only` ni `test.fixme` en pruebas: la fábrica los rechaza.
- Estilos en `.scss`; sin estilos en línea salvo casos dinámicos.
- Los efectos secundarios (HTTP, storage) van detrás de servicios inyectables, no en componentes.
