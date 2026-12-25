# Plan de tareas

Cada tarea: plan corto, test, implementación, verificación y commit. **Tú** = lo que solo puedes hacer tú.

## Estado de la 1.0 · 22 de diciembre de 2026

| Tareas | Estado |
|---|---|
| T0 a T4 | Hechas y aprobadas |
| T5 | Hechas la camiseta, la sudadera, el pantalón y las zapatillas; con la 1.2 son doce artículos. Faltan la chaqueta, la gorra, las gafas, el reloj y la pulsera: no hay fotos |
| T6 a T10 y T12 | Hechas y probadas en Chromium, también la actualización desde la versión publicada antes. Falta probarlas en el iPhone |
| T11 | Pendiente de fotos. La app ya admite esos artículos: huecos, capas, anclas y filtros tienen sus tests |

## Versión 1.1 · 24 de diciembre de 2026

| # | Tarea | Hecho cuando |
|---|---|---|
| M1 | Movimiento natural de pie (HU-09) | Mismo esqueleto en maniquí y ropa, comprobado por test; pies fijos y sin cruces apreciables con todas las prendas |
| M2 | Foto del outfit y portadas (HU-04 y HU-11) | Se guarda y se comparte; las portadas se rehacen solas si cambia algo |
| M3 | Favoritos, etiquetas y duplicar (HU-05) | Tests de datos; una base y una copia de la 1.0 se abren sin perder nada |
| M4 | Comparar dos outfits (HU-12) | Dos avatares a la vez, en móvil y ordenador |
| M5 | Sitios (HU-10) | Catorce, revisados por los cuatro lados en móvil y ordenador, dentro del límite de peso |
| M6 | Nuca de mi cabeza, ojos que miran y parpadeo | Imágenes de la cabeza; la cara no cambia |
| M7 | Interfaz nueva | Todas las pantallas revisadas en móvil, ordenador, móvil pequeño y en horizontal |

**En el iPhone falta comprobar** la fluidez y el calor, compartir una foto, el uso sin conexión y la actualización desde la 1.0. La cabeza hay que volver a importarla: la que ya está sigue valiendo, pero sin la nuca nueva y sin parpadear.

## Versión 1.2 · 24 de diciembre de 2026

| # | Tarea | Hecho cuando |
|---|---|---|
| R1 | Mi cara, rehecha desde cero: forma, piel, ojos, boca, orejas, cejas, barba y pelo | Imágenes junto a las fotos y junto a la anterior, de cerca y en el visor; contrato comprobado por test |
| R2 | Luz propia para la piel y los ojos en el visor | Test que avisa si una versión nueva de three mueve lo que toca |
| R3 | Cuello del maniquí sin venas marcadas y sin rendijas en la junta con la cabeza | Imágenes de cerca con las dos cabezas; la junta, comprobada por test |
| R4 | Ocho artículos nuevos: tres sudaderas, tres pantalones y dos zapatillas | Imágenes junto a las fotos; sin cruces en reposo entre los que se llevan juntos, y las cinco posturas revisadas |

**En el iPhone falta comprobar** la fluidez con la cara nueva, que tiene más detalle. Hay que volver a importarla.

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
