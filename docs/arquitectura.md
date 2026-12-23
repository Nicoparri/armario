# Arquitectura

Estado: **aprobado** · 21 de diciembre de 2026

## 1. Vista general

```mermaid
flowchart LR
  P[privado/: fotos y medidas] --> B[Claude Code: scripts de Blender]
  B -->|maniquí, prendas, catálogo| R[(Repositorio público)]
  B -->|mi-cabeza.glb| P
  R -->|GitHub Actions a mano| W[GitHub Pages]
  W --> A[PWA en iPhone y ordenador]
  P -->|importar a mano| A
  A --> D[(IndexedDB del dispositivo)]
```

## 2. App

- **Expo SDK 58**, solo objetivo web en la v1: `npx create-expo-app@latest --template default@sdk-58`. Node 22.13+ o 24.3+.
- `web.output: "single"` (SPA), puesto a mano: la plantilla de SDK 58 trae `"server"`, que exige un servidor y no sirve en GitHub Pages. El renderizado estático ejecuta el código en Node, donde no hay WebGL.
- `asyncRoutes: { web: false }` en el plugin `expo-router`: SDK 58 parte las rutas en trozos por defecto y eso complica las actualizaciones sin conexión.
- Sin la página `/_sitemap` que añade Expo Router. Se quita en `extra.router`: la configuración que Expo incluye en la web no recoge las opciones del plugin.
- Áreas seguras con CSS `env(safe-area-inset-*)` y `viewport-fit=cover`: Expo Router ya no las da en web.
- `expo-env.d.ts` no va en git y sin él falla el typecheck: la CI lo genera antes.
- `experiments.baseUrl: "/armario"`, igual que el repositorio (distingue mayúsculas). El manifest, `start_url`, `scope`, iconos, registro del service worker y modelos usan ese prefijo.
  - Expo solo lo añade a lo que genera él. En `public/index.html` y `manifest.json` se escribe a mano, y un test comprueba que coincide.
  - En el código se lee de `process.env.EXPO_BASE_URL`.
- **3D:** `three` 0.187 (fijada) + `@react-three/fiber` 9.8, probados con React 19.3. Sin drei: Metro lo incluía entero y el JS pasaba de 2,3 a 6,3 MB. La carga de GLB usa los módulos de `three/addons`. El visor recibe solo props serializables, para poder convertirlo en componente `'use dom'` si algún día hay app nativa.
  - GLB sin Draco (su decodificador se descarga de un CDN): el cargador no lleva decodificador y un archivo con Draco se rechaza. Las prendas guardan sus vértices compactados (`KHR_mesh_quantization`) y el brillo de la tela (`KHR_materials_sheen`), y las cabezas, el de los ojos (`KHR_materials_clearcoat`) y el de la piel (`KHR_materials_specular`): three lee las cuatro extensiones sin decodificador.
  - iOS puede descartar el contexto WebGL en segundo plano: el visor lo detecta y se vuelve a montar.
  - `dpr={[1, 2]}`, `frameloop="demand"` y `touch-action: none` en el canvas.
  - Cámara propia (`orbita.ts`, `mirador.ts` y `gestos.ts`) en vez de `OrbitControls`: encuadra siempre el cuerpo entero sea cual sea el hueco, acerca hacia la altura que se toca y no deja perder el avatar. También se maneja con el teclado.
  - Caché propia de modelos (`modelos.ts`): conserva abiertos los 12 últimos y libera la memoria del resto. Como los modelos abiertos se comparten entre conjuntos, `avatar.ts` decide de nuevo, cada vez que viste el avatar, qué nodos se ven y qué tono lleva la piel: así no queda rastro de lo anterior.
  - Al cambiar de artículo se mantiene lo anterior hasta que lo nuevo está cargado; el catálogo se abre por adelantado cuando el avatar ya se ve. Si un modelo tarda, su ficha lo indica; si falla, el artículo se quita y se ofrece reintentarlo.
- **Interfaz:** elementos HTML y CSS Modules, no componentes de React Native. La v1 es solo web y así se usan directamente `<dialog>`, `:focus-visible`, las áreas seguras y las consultas de medios. `react-native-web` sigue instalado porque Expo Router lo necesita.
  - `src/theme/global.css` es el único sitio con colores, tamaños y tiempos. La interfaz es tinta y papel; el único color lo pone la ropa: `src/theme/papel.ts` tiñe el fondo del visor y las fichas con el de lo que se lleva puesto, a luminosidad fija para que se vean igual de bien las prendas claras y las oscuras.
  - El visor vive en el marco común (`src/components/marco.tsx`), fuera de las rutas: cambiar de sección no lo vuelve a cargar.
  - Dos repartos, con una sola condición de medios (`PANTALLA_ANCHA`, igual en todas las hojas de estilo): visor encima del panel en el móvil, y al lado en pantallas anchas y en móviles en horizontal.
- **Rutas:** `/`, `/ropa`, `/outfits` y `/ajustes`. El armario no puede estar en `/armario`: coincide con el `baseUrl` y Expo Router lo quita de la dirección.
- **Datos:** IndexedDB (librería `idb`). No usar `expo-sqlite`: en web exige cabeceras COOP y COEP que GitHub Pages no permite configurar.
  - Pedir `navigator.storage.persist()`.
  - Los cambios de esquema se hacen por pasos en `src/db/base.ts`, y un test migra una base de la versión 1 sin perder la cabeza guardada.
  - No haber podido leer no es lo mismo que no tener nada: la app lo dice, deja reintentarlo y, hasta conseguirlo, no sobrescribe lo que se llevaba puesto.
  - Copia de seguridad: un JSON con `formato`, `version`, los outfits y la cabeza en base64. Se valida entera antes de tocar nada, también que la cabeza se pueda abrir, y se restaura en una sola transacción. En la app instalada en iOS se entrega con el menú Compartir; en el resto, como descarga.
  - Con dos pestañas abiertas, los outfits se vuelven a leer al volver a una, y cambiar uno lee y escribe en la misma transacción: uno borrado no reaparece.
  - Safari y la app de la pantalla de inicio no comparten almacenamiento: la cabeza se importa **dentro de la app instalada**.
  - El selector de archivos no debe filtrar por `accept=".glb"` (iOS puede dejar el archivo en gris); se valida en código.
- **Estado de interfaz:** Zustand, un almacén por tema en `src/estado/`. Lo puesto se guarda en cada cambio y se recupera al abrir. Las reglas (huecos, filtros, copia, cámara) son funciones puras con sus tests.
- **Offline:** service worker generado con Workbox (`generateSW`) sobre `dist/`.
  - Subir `maximumFileSizeToCacheInBytes` a 6 MB: por defecto se omiten los archivos de más de 2 MB y solo se avisa. Cualquier aviso de Workbox hace fallar la compilación.
  - Definir `globIgnores` sin `node_modules`: Workbox ignora esas carpetas por defecto y Expo exporta iconos y fuentes en `dist/assets/node_modules/`.
  - Lo genera `tools/web/preparar-dist.mjs` y guarda todo `dist/` salvo `404.html` y `metadata.json`; `navigateFallback` apunta a `index.html`.
  - El mismo script añade una política CSP: la web publicada no puede conectarse a otros sitios. Y se detiene si encuentra algo personal: reconoce la cabeza y la copia de seguridad por su contenido, tengan el nombre que tengan.
  - `tools/web/licencias.mjs` reúne en `licencias.txt` los avisos de las librerías que van en la web.
  - En la primera visita se registra cuando el avatar ya se ve, para no quitarle conexión. En las siguientes, al arrancar.
  - La actualización avisa y recarga (`workbox-window`); no se cambia de versión a mitad de uso.
  - La app avisa cuando la descarga ha terminado y, si falla, deja repetirla en Ajustes. Safari y la app instalada se descargan por separado.
- **Publicación:** flujo de GitHub Actions lanzado a mano (`workflow_dispatch`), con GitHub Actions como origen en los ajustes de Pages. Compila desde un clon limpio, donde `privado/` no existe. Solo el último paso, que no ejecuta código de terceros, tiene permiso para publicar. Un script de Node copia `index.html` a `404.html`: recargar una ruta interna funciona, aunque la primera vez GitHub responda con código 404.

## 3. Mi cabeza, a partir de tres fotos

**Captura:** tres fotos de la cara a la misma distancia, con luz difusa y gesto neutro: frente, tres cuartos y perfil. Se guardan en `privado/cabeza/`, junto a `puntos.json`, que lleva los puntos marcados a mano sobre ellas (ojos, contorno de los párpados, nariz, boca, orejas, contorno, línea del pelo) y la forma del peinado. El escaneo 3D se descartó: con fotos no hace falta otra persona ni otra app.

**Proceso (`tools/blender/procesar_cabeza.py` y el paquete `tools/blender/cabeza/`):**
1. Ajustar a la vez la posición de las tres cámaras y los controles faciales de MPFB para que la cabeza del maniquí pase por los puntos. El borde del cuello no se mueve, así que encaja con el maniquí.
2. Proyectar las fotos sobre esa malla, igualar su luz y mezclarlas en una textura de 2048 px. Hacia el cuello se funden con la piel del maniquí.
3. Hacer la cara simétrica y acercarla un 25 % a la ideal del maniquí, salvo los ojos (`PARECIDO` en el script), y aplicarle los cambios a gusto: mentón algo más marcado y labios más llenos (`RETOQUES`). Es la forma que se exporta.
4. Dar a los párpados la abertura de las fotos y ceñirlos al globo del ojo, que se coloca según la profundidad del entrecejo (`parpados.py`). El maniquí público usa lo mismo sin cambiar la forma de sus ojos.
5. Generar los ojos, las pestañas y el pelo: un volumen con el pelo de las fotos y mechones con transparencia. El que taparía una gorra va en `pelo_superior`.
6. Guardar el tono de piel dentro del GLB; la app lo aplica al maniquí al importar. El maniquí público no cambia.
7. Guardar en `privado/salida/mi-cabeza.glb` (≤ 10 MB y menos de 150 000 triángulos) y dejar en `privado/salida/revision/` las imágenes junto a las fotos y con gorra y gafas de prueba.

**Límites:** las fotos no enseñan la nuca ni el lateral izquierdo. La nuca es una estimación y el lateral izquierdo es el derecho reflejado.

## 4. Contrato de modelos

Sin esto las piezas no encajan. Un test abre cada GLB y comprueba nodos, unidades, orientación y peso (nunca mis medidas). El de `mi-cabeza.glb` solo se ejecuta en local, porque el archivo es privado.

- Metros, eje Y arriba, mirando a +Z, origen en el suelo entre los pies, pose en A.
- **Maniquí (`public/models/maniqui.glb`, ≤ 5 MB y menos de 120 000 triángulos):** tono de piel genérico y cuerpo partido en nodos `cuello`, `cabeza`, `torso`, `cadera`, `mano_*`, `brazo_*`, `antebrazo_*`, `muslo_*`, `pierna_*`, `pie_*` (con `_izq` y `_der`). Materiales `piel`, `ropa_interior`, `ropa_interior_goma` y los de la cara genérica: `ojos`, `cejas`, `pestanas` y `boca`. Izquierda y derecha son las del cuerpo: la izquierda queda en +X.
- **Tono de piel:** la textura de `piel` no lleva tono propio; su color lineal medio es `color_medio` (en los `extras` del material). La app pone como color del material el `tono_piel` de la cabeza, en lineal, dividido entre `color_medio`.
- **Anclas** (nodos vacíos): `anchor_gorra`, `anchor_gafas`, `anchor_muneca_izq`, `anchor_muneca_der`. La de la gorra está en el centro de la cabeza, a la altura de la frente; la de las gafas, en el puente de la nariz; ambas sin giro. Las de las muñecas están en el centro de la muñeca, con +Y hacia el codo y +Z hacia el dorso de la mano (la esfera del reloj).
- **Ropa y calzado:** modelados en el espacio del maniquí, sin transformaciones pendientes. Declaran en `hides` las zonas que tapan por completo.
- **Zonas de prenda:** los superiores se parten en `prenda_torso`, `prenda_manga_izq` y `prenda_manga_der`; los inferiores, en `prenda_cadera`, `prenda_pernera_izq` y `prenda_pernera_der`; los de cuerpo entero usan las que tengan de ambos grupos. El `hides` de una prenda exterior puede incluir estas zonas además de las del cuerpo.
- **Calzado:** un nodo por pie, `calzado_izq` y `calzado_der`.
- **Mangas largas:** terminan antes del ancla de la muñeca, para dejar sitio al reloj y la pulsera.
- **Gorras, gafas, relojes y pulseras:** modelados respecto a su ancla. El borde de las gorras baja hacia la nuca, porque el pelo que queda por debajo sigue visible.
- **Mi cabeza:** nodos `cabeza` y `pelo_superior`, el tono de piel (`tono_piel` en `extras`) y sus propias `anchor_gorra` y `anchor_gafas`, que sustituyen a las del maniquí (posición y escala).
- El suelo del visor se coloca en el punto más bajo de lo visible, para que las suelas no se hundan.

## 5. Modelado

- Blender instalado en el portátil y ejecutado sin interfaz: `blender --background --python <script>`.
- Cuerpo base de MakeHuman, recursos CC0. Lo genera por script la extensión MPFB 2, que se instala una vez desde el catálogo oficial de Blender: `blender --online-mode --command extension install --sync --enable mpfb`.
- Texturas de la piel, los ojos y las cejas: paquetes CC0 de MakeHuman (`system_assets` y `skins02`). `tools/blender/recursos.py` descarga solo los archivos que hacen falta, comprueba su huella y los deja en `tools/blender/recursos/`, fuera de git.
- `tools/blender/maniqui.py` parte de un cuerpo de proporciones ideales con mi estatura y lo acerca a `privado/medidas.json` según `PARECIDO` (0,35; con 1 las cumpliría todas). Lo pone en pose A, lo subdivide, lo parte en zonas, le da piel (`piel.py`: color, sombras de contacto y relieve) y ropa interior con grosor, y exporta `maniqui.glb`. Las imágenes y el informe de medidas quedan en `privado/salida/revision/`.
- Luz del visor (`src/viewer/estudio.tsx`): el entorno `RoomEnvironment` de three, que se genera en el dispositivo sin descargar nada, luz de relleno, un foco con sombra y dos contraluces. Todo gira con la cámara, como si fuera el avatar el que da la vuelta, y así la espalda no queda a oscuras. Las sombras las dan las propias piezas, menos las manos: la suya caería suelta sobre el muslo (`modelos.ts`).
- Pelo en el visor (`src/viewer/modelos.ts`): los materiales con recorte de transparencia se dibujan en dos pasadas, el centro opaco y luego los bordes translúcidos. Por eso el lienzo es opaco.
- Ropa (`tools/blender/prendas.py` y `ropa/`): de las dos fotos salen los contornos, marcados a mano en `privado/ropa/marcas.json`, y con ellos un patrón de paneles. Un simulador de tela propio los cose sobre el maniquí y sobre la prenda de debajo; la caída se exporta como malla fija. El color de la tela es uniforme, y de las fotos solo salen los estampados y bordados: así no pasan manchas, arrugas ni la luz de la habitación. Si cambia el maniquí o el pantalón, hay que regenerar lo que va encima. Al terminar cada prenda, `ropa/conjuntos.py` comprueba que no atraviesa a las que se llevan con ella.
- Zapatillas (`tools/blender/zapatillas.py` y `calzado/`): la horma se ajusta a la vez a las vistas de las dos fotos (`privado/ropa/marcas-zapatillas.json`), que también dan la textura. La derecha es la izquierda reflejada, con los textos al derecho.
- Miniaturas (`tools/blender/miniaturas.py`): el artículo solo, sobre transparente, a partir de su modelo.
- Cada entrega se revisa con imágenes desde cuatro ángulos.

## 6. Estructura

```
public/              manifest, iconos, models/, thumbs/
src/app/             rutas: vestidor (/), armario (/ropa), outfits, ajustes
src/screens/  src/components/  src/hooks/  src/utils/
src/theme/           sistema de diseño y tinte del papel
src/estado/          almacenes de Zustand
src/viewer/          visor 3D: modelos, avatar, cámara y escenografía
src/catalog/         catalog.json, tipos, validación, filtros y reglas para vestir
src/db/              IndexedDB, migraciones y copia de seguridad
src/pwa/             service worker, instalación y versión nueva
src/pruebas/         ayudas para probar pantallas
tools/blender/       scripts de generación
tools/modelos/       tests del contrato de modelos
tools/web/           service worker, política de contenido y licencias de dist/
privado/             todo lo personal (ignorado por git)
.github/workflows/   comprobaciones y publicación
docs/
```

**Catálogo:** `id`, `name`, `category`, `colors`, `seasons`, `occasions`, `model`, `thumb`, `hides`, `addedIn`.
**IndexedDB (versión 2):** `avatar` (archivo de la cabeza), `outfits` (id, nombre, fechas, artículo por hueco) y `sesion` (lo puesto y el outfit abierto).

## 7. Riesgos

| Riesgo | Mitigación |
|---|---|
| El 3D no carga bien bajo el `baseUrl` o sin conexión | Se prueba en T2 con un modelo de ejemplo, antes de modelar |
| La cabeza no se parece, sobre todo el pelo | Corregir los puntos de `puntos.json` o repetir las fotos con mejor luz |
| Se nota la unión del cuello | La cabeza comparte el borde y las normales del maniquí, y su textura acaba en la misma piel con el mismo tono |
| Las prendas se atraviesan | `hides` por zona del cuerpo y de la prenda de debajo, separación por capas y prueba de conjunto en T5 |
| Publicar algo personal | Todo en `privado/`, compilación desde un clon limpio, revisión antes de cada push |
| iOS borra los datos | App instalada, `persist()` y copia de seguridad |
| La web pública muestra mis proporciones | Asumido; si molesta, usar un maniquí genérico |

## 8. Más adelante

Si se quiere app nativa: el mismo visor como componente DOM y compilación sin firmar para instalar con Sideloadly (gratis, caduca cada 7 días).
