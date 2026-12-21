# Arquitectura

Estado: **borrador pendiente de aprobación** · 21 de diciembre de 2026

## 1. Vista general

```mermaid
flowchart LR
  P[privado/: fotos, medidas, escaneo] --> B[Claude Code: scripts de Blender]
  B -->|maniquí, prendas, catálogo| R[(Repositorio público)]
  B -->|mi-cabeza.glb| P
  R -->|npm run deploy| W[GitHub Pages]
  W --> A[PWA en iPhone y ordenador]
  P -->|importar a mano| A
  A --> D[(IndexedDB del dispositivo)]
```

## 2. App

- **Expo SDK 58**, solo objetivo web en la v1: `npx create-expo-app@latest --template default@sdk-58`. Node 22.13+ o 24.3+.
- `web.output: "single"` (SPA). El renderizado estático ejecuta el código en Node, donde no hay WebGL.
- `experiments.baseUrl: "/<nombre-del-repo>"`. El manifest, `start_url`, `scope`, iconos, registro del service worker y modelos usan ese prefijo.
- **3D:** `three` + `@react-three/fiber` + `@react-three/drei`. Comprobar en T2 qué versiones son compatibles con el React del SDK. El visor recibe solo props serializables, para poder convertirlo en componente `'use dom'` si algún día hay app nativa.
  - GLB sin Draco (su decodificador se descarga de un CDN). Si hace falta comprimir, meshopt.
  - `dpr={[1, 2]}`, `frameloop="demand"` y `touch-action: none` en el canvas.
- **Datos:** IndexedDB (librería `idb`). No usar `expo-sqlite`: en web exige cabeceras COOP y COEP que GitHub Pages no permite configurar.
  - Pedir `navigator.storage.persist()`.
  - Safari y la app de la pantalla de inicio no comparten almacenamiento: la cabeza se importa **dentro de la app instalada**.
  - El selector de archivos no debe filtrar por `accept=".glb"` (iOS puede dejar el archivo en gris); se valida en código.
- **Estado de interfaz:** Zustand.
- **Offline:** service worker generado con Workbox (`generateSW`) sobre `dist/`.
  - Subir `maximumFileSizeToCacheInBytes` a 6 MB: por defecto se omiten los archivos de más de 2 MB.
  - `globPatterns` debe incluir `glb` y `webp`; `navigateFallback` apunta a `index.html` con el prefijo.
  - La actualización avisa y recarga; no se cambia de versión a mitad de uso.
- **Publicación:** `gh-pages --nojekyll -d dist` a la rama `gh-pages` (Expo genera carpetas que empiezan por `_`). Un script de Node (sirve en Windows) copia `index.html` a `404.html`.

## 3. Cabeza escaneada

**Captura (la hace otra persona):** app Scaniverse (gratuita, sin LiDAR obligatorio), luz difusa, sin gafas ni gorra, pelo lo más recogido posible, gesto neutro, sin moverse; varias vueltas a distintas alturas. Exportar en GLB u OBJ con textura a `privado/escaneo/`.

**Proceso (`tools/blender/procesar_cabeza.py`):**
1. Importar, recortar por el cuello y limpiar restos sueltos.
2. Orientar y escalar al espacio del maniquí usando el contorno de cabeza y puntos de referencia (ojos, nariz, orejas, coronilla). Si el ajuste no convence en las imágenes, yo marco los puntos en Blender.
3. Separar el pelo que taparía una gorra en `pelo_superior`.
4. Reducir a unos 30 000 triángulos y textura de 2048 px; ajustar el tono de piel del maniquí.
5. Guardar en `privado/salida/mi-cabeza.glb` (≤ 10 MB).

## 4. Contrato de modelos

Sin esto las piezas no encajan. Un test abre cada GLB y lo comprueba.

- Metros, eje Y arriba, mirando a +Z, origen en el suelo entre los pies, pose en A.
- **Maniquí (`public/models/maniqui.glb`):** cuerpo partido en nodos `cuello`, `cabeza`, `torso`, `cadera`, `mano_*`, `brazo_*`, `antebrazo_*`, `muslo_*`, `pierna_*`, `pie_*` (con `_izq` y `_der`).
- **Anclas** (nodos vacíos): `anchor_gorra`, `anchor_gafas`, `anchor_muneca_izq`, `anchor_muneca_der`.
- **Ropa y calzado:** modelados en el espacio del maniquí, sin transformaciones pendientes. Declaran en `hides` las zonas del cuerpo que tapan por completo.
- **Gorras, gafas, relojes y pulseras:** modelados respecto a su ancla.
- **Mi cabeza:** nodos `cabeza` y `pelo_superior`, y sus propias `anchor_gorra` y `anchor_gafas`, que sustituyen a las del maniquí (posición y escala).
- El suelo del visor se coloca en el punto más bajo de lo visible, para que las suelas no se hundan.

## 5. Modelado

- Blender instalado en el portátil y ejecutado sin interfaz: `blender --background --python <script>`.
- Cuerpo base de MakeHuman (MPFB2, recursos CC0). En T3 comprobar que se puede generar por script; si no, se exporta una vez desde la interfaz.
- Prendas: una plantilla por categoría, ajustada a las medidas reales; la caída se calcula una vez y se exporta como malla fija. Texturas de las fotos, con perspectiva corregida, de 1024 px.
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
docs/
```

**Catálogo:** `id`, `name`, `category`, `colors`, `seasons`, `occasions`, `model`, `thumb`, `hides`, `addedIn`.
**IndexedDB:** `outfits` (id, nombre, fechas, artículo por hueco) y `avatar` (archivo de la cabeza).

## 7. Riesgos

| Riesgo | Mitigación |
|---|---|
| El 3D no carga bien bajo el `baseUrl` o sin conexión | Se prueba en T2 con un modelo de ejemplo, antes de modelar |
| El escaneo sale mal, sobre todo el pelo | Repetir con mejor luz; retocar en Blender; gorra o pelo recogido |
| Se nota la unión del cuello | La cabeza solapa unos centímetros el cuello; revisar en T4 |
| Las prendas se atraviesan | `hides` por zona, separación por capas y prueba de conjunto en T5 |
| Publicar algo personal | Todo en `privado/`, revisión antes de cada push |
| iOS borra los datos | App instalada, `persist()` y copia de seguridad |
| La web pública muestra mis proporciones | Asumido; si molesta, usar un maniquí genérico |

## 8. Más adelante

Si se quiere app nativa: el mismo visor como componente DOM y compilación sin firmar para instalar con Sideloadly (gratis, caduca cada 7 días).
