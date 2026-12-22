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
- Áreas seguras con CSS `env(safe-area-inset-*)` y `viewport-fit=cover`: Expo Router ya no las da en web.
- `expo-env.d.ts` no va en git y sin él falla el typecheck: la CI lo genera antes.
- `experiments.baseUrl: "/armario"`, igual que el repositorio (distingue mayúsculas). El manifest, `start_url`, `scope`, iconos, registro del service worker y modelos usan ese prefijo.
  - Expo solo lo añade a lo que genera él. En `public/index.html` y `manifest.json` se escribe a mano, y un test comprueba que coincide.
  - En el código se lee de `process.env.EXPO_BASE_URL`.
- **3D:** `three` 0.187 (fijada) + `@react-three/fiber` 9.8, probados con React 19.3. Sin drei: Metro lo incluía entero y el JS pasaba de 2,3 a 6,3 MB. La carga de GLB y el giro usan los módulos de `three/addons`. El visor recibe solo props serializables, para poder convertirlo en componente `'use dom'` si algún día hay app nativa.
  - GLB sin Draco (su decodificador se descarga de un CDN): el cargador no lleva decodificador y un archivo con Draco se rechaza. Si hace falta comprimir, meshopt.
  - iOS puede descartar el contexto WebGL en segundo plano: el visor lo detecta y se vuelve a montar.
  - `dpr={[1, 2]}`, `frameloop="demand"` y `touch-action: none` en el canvas.
- **Datos:** IndexedDB (librería `idb`). No usar `expo-sqlite`: en web exige cabeceras COOP y COEP que GitHub Pages no permite configurar.
  - Pedir `navigator.storage.persist()`.
  - Safari y la app de la pantalla de inicio no comparten almacenamiento: la cabeza se importa **dentro de la app instalada**.
  - El selector de archivos no debe filtrar por `accept=".glb"` (iOS puede dejar el archivo en gris); se valida en código.
- **Estado de interfaz:** Zustand.
- **Offline:** service worker generado con Workbox (`generateSW`) sobre `dist/`.
  - Subir `maximumFileSizeToCacheInBytes` a 6 MB: por defecto se omiten los archivos de más de 2 MB y solo se avisa. Cualquier aviso de Workbox hace fallar la compilación.
  - Definir `globIgnores` sin `node_modules`: Workbox ignora esas carpetas por defecto y Expo exporta iconos y fuentes en `dist/assets/node_modules/`.
  - Lo genera `tools/web/preparar-dist.mjs` y guarda todo `dist/` salvo `404.html` y `metadata.json`; `navigateFallback` apunta a `index.html`.
  - El mismo script añade una política CSP: la web publicada no puede conectarse a otros sitios.
  - La actualización avisa y recarga (`workbox-window`); no se cambia de versión a mitad de uso.
  - La app avisa cuando la descarga ha terminado. Safari y la app instalada se descargan por separado.
- **Publicación:** flujo de GitHub Actions lanzado a mano (`workflow_dispatch`), con GitHub Actions como origen en los ajustes de Pages. Compila desde un clon limpio, donde `privado/` no existe. Un script de Node copia `index.html` a `404.html`: recargar una ruta interna funciona, aunque la primera vez GitHub responda con código 404.

## 3. Mi cabeza, a partir de tres fotos

**Captura:** tres fotos de la cara a la misma distancia, con luz difusa y gesto neutro: frente, tres cuartos y perfil. Se guardan en `privado/cabeza/`, junto a `puntos.json`, que lleva los puntos marcados a mano sobre ellas (ojos, nariz, boca, orejas, contorno, línea del pelo) y la forma del peinado. El escaneo 3D se descartó: con fotos no hace falta otra persona ni otra app.

**Proceso (`tools/blender/procesar_cabeza.py` y el paquete `tools/blender/cabeza/`):**
1. Ajustar a la vez la posición de las tres cámaras y los controles faciales de MPFB para que la cabeza del maniquí pase por los puntos. El borde del cuello no se mueve, así que encaja con el maniquí.
2. Proyectar las fotos sobre esa malla, igualar su luz y mezclarlas en una textura de 2048 px. Hacia el cuello se funden con la piel del maniquí.
3. Hacer la cara simétrica y acercarla un 25 % a la ideal del maniquí, salvo los ojos (`PARECIDO` en el script). Es la forma que se exporta.
4. Generar los ojos, las pestañas y el pelo: un volumen con el pelo de las fotos y mechones con transparencia. El que taparía una gorra va en `pelo_superior`.
5. Guardar el tono de piel dentro del GLB; la app lo aplica al maniquí al importar. El maniquí público no cambia.
6. Guardar en `privado/salida/mi-cabeza.glb` (≤ 10 MB y menos de 150 000 triángulos) y dejar en `privado/salida/revision/` las imágenes junto a las fotos y con gorra y gafas de prueba.

**Límites:** las fotos no enseñan la nuca ni el lateral izquierdo. La nuca es una estimación y el lateral izquierdo es el derecho reflejado.

## 4. Contrato de modelos

Sin esto las piezas no encajan. Un test abre cada GLB y comprueba nodos, unidades, orientación y peso (nunca mis medidas). El de `mi-cabeza.glb` solo se ejecuta en local, porque el archivo es privado.

- Metros, eje Y arriba, mirando a +Z, origen en el suelo entre los pies, pose en A.
- **Maniquí (`public/models/maniqui.glb`, ≤ 5 MB y menos de 120 000 triángulos):** tono de piel genérico y cuerpo partido en nodos `cuello`, `cabeza`, `torso`, `cadera`, `mano_*`, `brazo_*`, `antebrazo_*`, `muslo_*`, `pierna_*`, `pie_*` (con `_izq` y `_der`). Materiales `piel`, `ropa_interior`, `ropa_interior_goma` y los de la cara genérica: `ojos`, `cejas`, `pestanas` y `boca`. Izquierda y derecha son las del cuerpo: la izquierda queda en +X.
- **Tono de piel:** la textura de `piel` no lleva tono propio; su color lineal medio es `color_medio` (en los `extras` del material). La app pone como color del material el `tono_piel` de la cabeza, en lineal, dividido entre `color_medio`.
- **Anclas** (nodos vacíos): `anchor_gorra`, `anchor_gafas`, `anchor_muneca_izq`, `anchor_muneca_der`. La de la gorra está en el centro de la cabeza, a la altura de la frente; la de las gafas, en el puente de la nariz; ambas sin giro. Las de las muñecas están en el centro de la muñeca, con +Y hacia el codo y +Z hacia el dorso de la mano (la esfera del reloj).
- **Ropa y calzado:** modelados en el espacio del maniquí, sin transformaciones pendientes. Declaran en `hides` las zonas que tapan por completo.
- **Zonas de prenda:** los superiores se parten en `prenda_torso`, `prenda_manga_izq` y `prenda_manga_der`; los inferiores, en `prenda_cadera`, `prenda_pernera_izq` y `prenda_pernera_der`; los de cuerpo entero usan las que tengan de ambos grupos. El `hides` de una prenda exterior puede incluir estas zonas además de las del cuerpo.
- **Mangas largas:** terminan antes del ancla de la muñeca, para dejar sitio al reloj y la pulsera.
- **Gorras, gafas, relojes y pulseras:** modelados respecto a su ancla. El borde de las gorras baja hacia la nuca, porque el pelo que queda por debajo sigue visible.
- **Mi cabeza:** nodos `cabeza` y `pelo_superior`, el tono de piel (`tono_piel` en `extras`) y sus propias `anchor_gorra` y `anchor_gafas`, que sustituyen a las del maniquí (posición y escala).
- El suelo del visor se coloca en el punto más bajo de lo visible, para que las suelas no se hundan.

## 5. Modelado

- Blender instalado en el portátil y ejecutado sin interfaz: `blender --background --python <script>`.
- Cuerpo base de MakeHuman, recursos CC0. Lo genera por script la extensión MPFB 2, que se instala una vez desde el catálogo oficial de Blender: `blender --online-mode --command extension install --sync --enable mpfb`.
- Texturas de la piel, los ojos y las cejas: paquetes CC0 de MakeHuman (`system_assets` y `skins02`). `tools/blender/recursos.py` descarga solo los archivos que hacen falta, comprueba su huella y los deja en `tools/blender/recursos/`, fuera de git.
- `tools/blender/maniqui.py` parte de un cuerpo de proporciones ideales con mi estatura y lo acerca a `privado/medidas.json` según `PARECIDO` (0,35; con 1 las cumpliría todas). Lo pone en pose A, lo subdivide, lo parte en zonas, le da piel (`piel.py`: color, sombras de contacto y relieve) y ropa interior con grosor, y exporta `maniqui.glb`. Las imágenes y el informe de medidas quedan en `privado/salida/revision/`.
- Luz del visor (`src/viewer/estudio.tsx`): el entorno `RoomEnvironment` de three, que se genera en el dispositivo sin descargar nada, un foco y un contraluz.
- Pelo en el visor (`src/viewer/modelo.ts`): los materiales con recorte de transparencia se dibujan en dos pasadas, el centro opaco y luego los bordes translúcidos. Por eso el lienzo es opaco.
- Prendas: una plantilla por categoría, ajustada al maniquí; la caída se calcula una vez y se exporta como malla fija. Texturas de las fotos, con perspectiva corregida, de 1024 px.
- Cada entrega se revisa con imágenes desde cuatro ángulos.

## 6. Estructura

```
public/              manifest, iconos, models/, thumbs/
src/app/             rutas: vestidor, armario, outfits, ajustes
src/screens/  src/components/  src/hooks/  src/utils/
src/viewer/          visor 3D
src/catalog/         catalog.json, tipos y validación
src/db/              IndexedDB, migraciones y copia de seguridad
tools/blender/       scripts de generación
privado/             todo lo personal (ignorado por git)
.github/workflows/   comprobaciones y publicación
docs/
```

**Catálogo:** `id`, `name`, `category`, `colors`, `seasons`, `occasions`, `model`, `thumb`, `hides`, `addedIn`.
**IndexedDB:** `outfits` (id, nombre, fechas, artículo por hueco) y `avatar` (archivo de la cabeza).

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
