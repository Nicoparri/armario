# Plan de tareas

Cada tarea: plan corto, test, implementación, verificación y commit. **Tú** = lo que solo puedes hacer tú.

## Fase 1: comprobar lo arriesgado

| # | Tarea | Quién | Hecho cuando |
|---|---|---|---|
| T0 | Instalar herramientas y crear el repositorio público vacío en GitHub | Tú | `node -v`, `git --version`, `claude --version` y Blender responden |
| T1 | Crear el proyecto Expo en la raíz sin perder la base, con lint, typecheck, Jest y CI | Claude Code | `npx expo-doctor` y `npx expo export -p web` sin errores; ningún archivo de `privado/` en git |
| T2 | Prueba de punta a punta: visor con un modelo de ejemplo, importar un archivo, manifest, service worker y publicación | Claude Code + Tú | En el iPhone, instalada y en modo avión, gira el modelo y conserva el archivo importado; sin errores 404 |

## Fase 2: modelado

| # | Tarea | Quién | Hecho cuando |
|---|---|---|---|
| T3 | Maniquí con mis proporciones | Claude Code | Imágenes de frente, lado y espalda aprobadas; contrato comprobado por test |
| T4 | Mi cabeza a partir del escaneo | Tú + Claude Code | Imágenes aprobadas, con y sin gorra y gafas de prueba |
| T5 | Camiseta, pantalón, chaqueta, zapatillas, gorra, gafas y reloj | Claude Code | Conjunto desde cuatro ángulos sin cruces apreciables |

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

Fotos y medidas en `privado/` → modelo y revisión con imágenes → entrada en el catálogo → subir versión → desplegar.
