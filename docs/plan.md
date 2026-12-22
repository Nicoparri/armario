# Plan de tareas

Cada tarea: plan corto, test, implementación, verificación y commit. **Tú** = lo que solo puedes hacer tú.

## Estado de la 1.0.0 · 22 de diciembre de 2026

| Tareas | Estado |
|---|---|
| T0 a T4 | Hechas y aprobadas |
| T5 | Hechas la camiseta, la sudadera, el pantalón y las zapatillas. Faltan la chaqueta, la gorra, las gafas, el reloj y la pulsera: no hay fotos |
| T6 a T10 y T12 | Hechas y probadas en Chromium, también la actualización desde la versión publicada antes. Falta probarlas en el iPhone |
| T11 | Pendiente de fotos. La app ya admite esos artículos: huecos, capas, anclas y filtros tienen sus tests |

## Fase 1: comprobar lo arriesgado

| # | Tarea | Quién | Hecho cuando |
|---|---|---|---|
| T0 | Instalar herramientas y crear el repositorio público vacío en GitHub | Tú | `node -v`, `git --version`, `claude --version` y Blender responden |
| T1 | Crear el proyecto Expo en la raíz sin perder la base y sin el código de ejemplo de la plantilla, con lint, typecheck, Jest y CI | Claude Code | `npx expo-doctor`, `npx expo export -p web`, lint, typecheck y tests sin errores; el typecheck pasa también en un clon limpio; ningún archivo de `privado/` en git |
| T2 | Prueba de punta a punta: visor con un modelo de ejemplo, importar un archivo, manifest, service worker, aviso de descarga completa y publicación con GitHub Actions | Claude Code + Tú | En el iPhone, instalada y en modo avión, gira el modelo y conserva el archivo importado; ningún archivo da 404 (se excluye el código 404 al recargar una ruta interna) |

## Fase 2: modelado

| # | Tarea | Quién | Hecho cuando |
|---|---|---|---|
| T3 | Maniquí con mis proporciones | Claude Code | Imágenes de frente, lado y espalda aprobadas; contrato comprobado por test |
| T4 | Mi cabeza a partir de tres fotos | Tú + Claude Code | Imágenes aprobadas, con y sin gorra y gafas de prueba |
| T5 | Camiseta, sudadera, pantalón, chaqueta, zapatillas, gorra, gafas y reloj | Claude Code | Conjunto desde cuatro ángulos sin cruces apreciables, también con sudadera bajo la chaqueta y reloj con manga larga |

**Punto de decisión tras T5:** si el parecido no basta, se ajusta antes de seguir.

## Fase 3: aplicación

| # | Tarea | Hecho cuando |
|---|---|---|
| T6 | Visor con maniquí e importación de cabeza (HU-01, HU-06) | Probado en iPhone y ordenador |
| T7 | Catálogo y filtros (HU-02) | Tests de filtros y catálogo |
| T8 | Vestir el avatar (HU-03) | Tests de huecos y capas |
| T9 | Outfits y copia de seguridad (HU-04, HU-05, HU-08) | Persisten y se restauran |
| T10 | Instalación y aviso de versión nueva (HU-07) | Actualiza una versión instalada |
| T11 | Resto del catálogo en tandas de 5 | Cada tanda aprobada con imágenes |
| T12 | Accesibilidad, rendimiento y README de portfolio | Requisitos del apartado 6 comprobados |

## Añadir artículos después

Fotos y medidas en `privado/` → modelo y revisión con imágenes → entrada en el catálogo → subir versión → lanzar la publicación en GitHub Actions.
