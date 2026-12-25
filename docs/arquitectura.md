# Arquitectura

Estado: 1.0 **aprobada** · 21 de diciembre de 2026. Ampliada para la 1.1 y la 1.2 · 24 de diciembre de 2026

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
- **3D:** `three` 0.187 (fijada) + `@react-three/fiber` 9.8, probados con React 19.3. Sin drei: Metro lo incluía entero y el JS pasaba de 2,3 a 6,3 MB. La carga de GLB usa los módulos de `three/addons`. Sus partes están en los apartados 3 y 4.
  - GLB sin Draco (su decodificador se descarga de un CDN): el cargador no lleva decodificador y un archivo con Draco se rechaza. Las prendas guardan sus vértices compactados (`KHR_mesh_quantization`) y el brillo de la tela (`KHR_materials_sheen`), y las cabezas, el de los ojos (`KHR_materials_clearcoat`), el de la piel (`KHR_materials_specular`) y el del pelo, que se estira a lo largo de cada mechón (`KHR_materials_anisotropy`): three lee las cinco extensiones sin decodificador.
  - iOS puede descartar el contexto WebGL en segundo plano: el visor lo detecta y se vuelve a montar.
  - Hay un solo lienzo, montado en el marco común y a pantalla completa: ni las secciones ni las fotos abren otro.
  - Cámara propia (`orbita.ts`, `mirador.ts` y `gestos.ts`) en vez de `OrbitControls`: encuadra el cuerpo entero en lo que dejan libre los paneles, acerca hacia la altura que se señala y no deja perder el avatar. Tocar una prenda, o su etiqueta, la enseña de cerca; otra vez, o fuera, y se ve entero. También se maneja con el teclado.
  - Caché propia de modelos (`modelos.ts`): conserva abiertos los 12 últimos y libera la memoria del resto.
  - Al cambiar de artículo se mantiene lo anterior hasta que lo nuevo está cargado **y preparado en la tarjeta gráfica**: compilar sus sombreadores y subir sus texturas de una vez pararía la imagen medio segundo, así que se hace a trozos, una textura por fotograma. El catálogo se abre por adelantado cuando el avatar ya se ve, hasta doce modelos a la vez en memoria; los demás, al ponérselos. Si un modelo tarda, su percha lo indica; si falla, el artículo se quita y se ofrece reintentarlo.
- **Interfaz:** elementos HTML y CSS Modules, no componentes de React Native. La app es solo web y así se usan directamente `<dialog>`, `:focus-visible`, las áreas seguras y las consultas de medios. `react-native-web` sigue instalado porque Expo Router lo necesita.
  - La idea es un vestidor de verdad: la ropa cuelga de una barra y se mece al pasarla (`perchero`, `percha`, `gancho`), y cada cosa puesta lleva su etiqueta cosida con un hilo a la prenda, que la sigue mientras el avatar se mueve (`etiquetas.tsx`). El hilo es una cuerda simulada y las etiquetas se apartan unas de otras; las cuentas están en `src/tejido/`, sin React.
  - Letra a medida (`src/theme/letra.ts`): Anybody es una tipografía variable que va de muy estrecha a muy ancha, y cada nombre se corta para llenar justo su etiqueta. Lo que ocupa cada letra se conoce de antemano (`anchuras.json`), así que no hay que medir nada en la página. Va en `public/fuentes/` con su licencia (OFL).
  - El color lo pone el sitio: `src/theme/tema.ts` saca de su fondo y su acento todos los colores de la interfaz, en OKLCH, y un test comprueba que el texto contrasta en todos. En el estudio lo pone la ropa, como en su papel (`papel.ts`). `src/theme/global.css` es el único sitio con tamaños y tiempos.
  - Dos repartos, con una sola condición de medios (`PANTALLA_ANCHA`, igual en todas las hojas de estilo): paneles sobre el avatar en el móvil, y una columna al lado en pantallas anchas y en móviles en horizontal.
  - Con «reducir movimiento» en el sistema, o desactivándolo en Ajustes, nada se mueve solo y los cambios son inmediatos.
- **Rutas:** `/`, `/ropa`, `/outfits` y `/ajustes`, con su sección en la barra; y `/sitio`, `/foto` y `/comparar`, que se abren desde ellas y se cierran con atrás. El armario no puede estar en `/armario`: coincide con el `baseUrl` y Expo Router lo quita de la dirección.
- **Datos:** IndexedDB (librería `idb`). No usar `expo-sqlite`: en web exige cabeceras COOP y COEP que GitHub Pages no permite configurar.
  - Pedir `navigator.storage.persist()`.
  - Los cambios de esquema se hacen por pasos en `src/db/base.ts`, y los tests migran bases de las versiones 1 y 2 sin perder la cabeza ni los outfits. Si la migración falla, la base se queda como estaba.
  - No haber podido leer no es lo mismo que no tener nada: la app lo dice, deja reintentarlo y, hasta conseguirlo, no sobrescribe lo que se llevaba puesto.
  - Copia de seguridad: un JSON con `formato`, `version`, los outfits, las preferencias y la cabeza en base64. Se leen también las de la 1.0. Se valida entera antes de tocar nada, también que la cabeza se pueda abrir, y se restaura en una sola transacción. En la app instalada en iOS se entrega con el menú Compartir; en el resto, como descarga.
  - Con dos pestañas abiertas, los outfits se vuelven a leer al volver a una, y cambiar uno lee y escribe en la misma transacción: uno borrado no reaparece.
  - Safari y la app de la pantalla de inicio no comparten almacenamiento: la cabeza se importa **dentro de la app instalada**.
  - El selector de archivos no debe filtrar por `accept=".glb"` (iOS puede dejar el archivo en gris); se valida en código.
  - Portadas de los outfits (`src/estado/portadas.ts` y `retratos.ts`): el visor retrata al avatar vestido, de uno en uno y entre fotograma y fotograma, y la imagen se guarda con una firma de lo que la hizo: artículos, sitio, cabeza y versión del visor. Si algo de eso cambia, se repite. La que se elige a mano en «Foto» no caduca.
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

## 3. El avatar se mueve

Todo pasa en `src/viewer/`, sin React: `Plato` junta a uno o dos `Personaje` con su ambiente y la cámara, y `visor.tsx` solo le dice qué enseñar y cuándo.

- **No hay animaciones grabadas.** El movimiento se calcula en cada fotograma (`movimiento/`) sumando capas: la respiración, el balanceo del equilibrio, el cambio de peso de una pierna a otra, la mirada y el parpadeo, lo que llega tarde (brazos y manos) y, de vez en cuando, un gesto. No es un bucle, pero la misma semilla da siempre lo mismo, y así se puede probar.
- **Mandos, no huesos.** Las capas escriben en unos mandos con sentido («cadera a la izquierda», «codo doblado») y `esqueleto.ts` los convierte en giros. Los pies están clavados: la cadera se mueve y las piernas se calculan desde el suelo, sin deslizarse. Las manos se apartan solas del muslo.
- **Reacciona:** se mira lo que se acaba de poner, saluda al abrir la app o al volver a ella después de un rato, y responde si se le toca. Para una foto se queda en la postura elegida.
- **Los modelos son compartidos y las figuras no.** `Figura` copia los nodos y el esqueleto y comparte mallas, materiales y texturas, así que puede haber dos avatares con la misma prenda.
- **Ritmo y batería** (`ritmo.ts`): con el dedo quieto, 30 fotogramas por segundo en un móvil; al tocarlo o cambiar algo, 60. Si el dispositivo no llega, baja la resolución. Tras tres minutos sin que nadie lo use, el avatar descansa y no se dibuja nada. Tampoco mientras lo tapa otra pantalla.

## 4. Sitios

Catorce, en `src/ambientes/ambientes.ts`: dos platós dibujados al momento (Estudio y Contraluz) y doce hechos con `tools/blender/ambientes.py`. Diez parten de panoramas HDR de Poly Haven (CC0); Pasarela y Neón son escenas propias, modeladas por script y calculadas con Cycles.

- **No es una foto de fondo.** `telon.ts` corta el rayo de cada píxel con el suelo y con una envolvente alrededor del punto desde el que se hizo el panorama. El suelo tiene perspectiva de verdad y, al girar, el sitio no patina.
- **El avatar está en el sitio:** lo iluminan el propio panorama y un foco con sombra que sustituye al sol, con su dirección, color y fuerza medidos en el HDR. La sombra oscurece el suelo solo lo que falta de esa luz. Si el suelo está mojado o pulido, lo refleja.
- **Desenfoque de objetivo**, hecho en HDR con un disco para que las luces formen círculos, y horneado en la imagen: en el dispositivo no hay posproceso.
- **Aire** en la GPU: copos, lluvia, hojas, polvo o destellos, que pasan por delante y por detrás del avatar.
- **Una luz de relleno acompaña a la cámara** y un contraluz separa la silueta: es una app de ropa y se tiene que ver también por la espalda.
- Cada sitio son `fondo.webp`, `suelo.webp`, `entorno.hdr` y `miniatura.webp` en `public/ambientes/<id>/`, y sus números en `src/ambientes/datos/<id>.json`. Como mucho 1 MB cada uno y 12 MB entre todos. `acabados.ts` guarda lo que se decide a ojo.
- El cambio de sitio y el de ropa se abren paso en círculo desde el avatar (`transicion.ts`): la primera imagen se congela y se funde con la siguiente.

## 5. Mi cabeza, a partir de tres fotos

**Captura:** tres fotos de la cara a la misma distancia, con luz difusa y gesto neutro: frente, tres cuartos y perfil. Se guardan en `privado/cabeza/`, junto a `puntos.json`, que lleva los puntos marcados a mano sobre ellas (ojos y contorno de los párpados, cejas, nariz, boca, orejas, contorno, línea del pelo), la forma del peinado y el tono del iris. El escaneo 3D se descartó: con fotos no hace falta otra persona ni otra app.

**Proceso (`tools/blender/procesar_cabeza.py` y el paquete `tools/blender/cabeza/`):**
1. **Cámaras y cráneo.** Se ajustan a la vez la posición de las tres cámaras y los controles faciales de MPFB para que la cabeza del maniquí pase por los puntos (`ajuste.py`). De ella solo queda el cráneo, que tapa el pelo.
2. **Cara.** La malla es la de ICT-FaceKit (`ict.py`): una cara media de escaneos de estudio con cien formas de identidad, párpados con grosor y labios que siguen por dentro. `retrato.py` la lleva a los mismos puntos y la coloca sobre el cuello del maniquí: los ojos y las orejas, donde están los suyos (en las fotos la barbilla está algo levantada), y el tamaño, el del contorno de cabeza medido. `escultura.py` la hace simétrica, la deja muy cerca de las fotos con un poco de la media (`PARECIDO`), alisa las mejillas, donde el ajuste deja hoyos que nadie tiene, y le aplica los cambios a gusto: ojos, nariz, mentón, labios y comisuras. `oreja.py` da a las orejas el contorno y los pliegues de la foto de perfil, que en la cara media son casi lisas. Todos son tablas al principio de su archivo.
3. **Malla.** `remallar.py` la hace más fina en ojos, labios, nariz y orejas, la corta y la cose vértice a vértice al cuello del maniquí, así que no hay junta.
4. **Piel** (`tez.py`, `relieve.py` y `vello.py`). Se pinta en dos páginas: la cara, de 2048 px, y la nuca con el cuello, de 1024. El color de base es sano y parejo, con las zonas de cualquier cara; de las fotos salen los lunares, el vello, las cejas y parte de las diferencias de tono, pero no su luz. Un mapa aparte guarda la luz del ambiente que llega a cada punto (rojo), la rugosidad (verde) y cuánta luz lo atraviesa (azul, solo las orejas).
5. **Ojos** (`mirada.py` y `parpadeo.py`). Cada globo es un nodo que gira en su sitio. El iris se pinta fibra a fibra, con los colores de las fotos. La sombra de los párpados, el lagrimal y las pestañas se mueven con la piel, y el parpadeo es el de ICT.
6. **Pelo** (`pelo.py` y `mechones.py`). Mechones con transparencia que siguen la dirección del peinado y se acortan hacia el cuello. El que taparía una gorra va en `pelo_superior`.
7. **Tono y anclas.** El tono de piel se guarda dentro del GLB; la app lo aplica al maniquí al importar. El sitio y el tamaño de la gorra y las gafas se miden en la malla terminada.
8. **Salida.** `privado/salida/mi-cabeza.glb` (≤ 10 MB y menos de 150 000 triángulos), con imágenes junto a las fotos y con gorra y gafas de prueba en `privado/salida/revision/`.

**En el visor** (`src/viewer/matices.ts`), la piel no recibe la luz como la tela. El borde de las sombras se vuelve rojizo, la luz directa no entra en los huecos aunque no proyecte sombra, y a contraluz atraviesa las orejas. Las luces que no dan sombra acaban poco a poco, y vista casi de canto la piel no refleja el sitio como un espejo: sin eso, el contorno de la mandíbula se veía blanco. A los ojos no les llegan las luces que taparían la nariz y las sienes. Y la córnea refleja la luz principal como una ventana, aunque el flequillo la tape: es el destello que da vida a la mirada. Son cambios en el sombreador de three: un test avisa si una versión nueva mueve los trozos que toca.

**Límites:** las fotos no enseñan la nuca ni el lateral izquierdo. La nuca es inventada, con el mismo pelo y un degradado natural hacia el cuello, y el lateral izquierdo es el derecho reflejado.

## 6. Contrato de modelos

Sin esto las piezas no encajan. Un test abre cada GLB y comprueba nodos, unidades, orientación y peso (nunca mis medidas). El de `mi-cabeza.glb` solo se ejecuta en local, porque el archivo es privado.

- Metros, eje Y arriba, mirando a +Z, origen en el suelo entre los pies, de pie y con los brazos caídos y relajados.
- **Maniquí (`public/models/maniqui.glb`, ≤ 5 MB y menos de 120 000 triángulos):** tono de piel genérico y cuerpo partido en nodos `cuello`, `cabeza`, `torso`, `cadera`, `mano_*`, `brazo_*`, `antebrazo_*`, `muslo_*`, `pierna_*`, `pie_*` (con `_izq` y `_der`). Materiales `piel`, `ropa_interior`, `ropa_interior_goma` y los de la cara genérica: `ojos`, `sombra_ojos`, `cejas`, `pestanas` y `boca`. Izquierda y derecha son las del cuerpo: la izquierda queda en +X.
- **Esqueleto** (`src/viewer/movimiento/huesos.ts`): los mismos 55 huesos, `hueso_*`, en el maniquí y en toda la ropa. En reposo ninguno tiene giro, solo posición. Cuatro huesos por vértice. La ropa hereda los pesos del cuerpo que tiene debajo, suavizados, y el calzado es rígido.
- **Cabezas:** rígidas, cuelgan de `hueso_cabeza`. Por dentro de la junta, `cuello` lleva una tira que tapa las rendijas del redondeo. Llevan `ojo_izq` y `ojo_der`, con el origen en el centro de cada globo, y la deformación `parpadeo` (1 = cerrados). Las de la 1.0, sin nada de eso, se siguen aceptando: no parpadean.
- **Tono de piel:** la textura de `piel` no lleva tono propio; su color lineal medio es `color_medio` (en los `extras` del material). La app pone como color del material el `tono_piel` de la cabeza, en lineal, dividido entre `color_medio`.
- **Anclas** (nodos vacíos): `anchor_gorra`, `anchor_gafas`, `anchor_muneca_izq`, `anchor_muneca_der`. La de la gorra está en el centro de la cabeza, a la altura de la frente; la de las gafas, en el puente de la nariz; ambas sin giro. Las de las muñecas están en el centro de la muñeca, con +Y hacia el codo y +Z hacia el dorso de la mano (la esfera del reloj).
- **Ropa y calzado:** modelados en el espacio del maniquí, sin transformaciones pendientes. Declaran en `hides` las zonas que tapan por completo.
- **Zonas de prenda:** los superiores se parten en `prenda_torso`, `prenda_manga_izq` y `prenda_manga_der`; los inferiores, en `prenda_cadera`, `prenda_pernera_izq` y `prenda_pernera_der`; los de cuerpo entero usan las que tengan de ambos grupos. El `hides` de una prenda exterior puede incluir estas zonas además de las del cuerpo.
- **Calzado:** un nodo por pie, `calzado_izq` y `calzado_der`.
- **Mangas largas:** terminan antes del ancla de la muñeca, para dejar sitio al reloj y la pulsera.
- **Gorras, gafas, relojes y pulseras:** modelados respecto a su ancla. El borde de las gorras baja hacia la nuca, porque el pelo que queda por debajo sigue visible.
- **Mi cabeza:** nodos `cabeza` y `pelo_superior`, el tono de piel (`tono_piel` en `extras`) y sus propias `anchor_gorra` y `anchor_gafas`, que sustituyen a las del maniquí (posición y escala). Los materiales `ojos`, `sombra_ojos`, `pelo` y los que empiezan por `piel` reciben la luz de `matices.ts`.
- El suelo del visor se coloca en el punto más bajo de lo visible, para que las suelas no se hundan.

## 7. Modelado

- Blender instalado en el portátil y ejecutado sin interfaz: `blender --background --python <script>`.
- Cuerpo base de MakeHuman, recursos CC0. Lo genera por script la extensión MPFB 2, que se instala una vez desde el catálogo oficial de Blender: `blender --online-mode --command extension install --sync --enable mpfb`.
- Texturas de la piel, los ojos y las cejas: paquetes CC0 de MakeHuman (`system_assets` y `skins02`). La cara base de mi cabeza: ICT-FaceKit, del USC Institute for Creative Technologies, con licencia MIT. `tools/blender/recursos.py` descarga solo los archivos que hacen falta, comprueba su huella y los deja en `tools/blender/recursos/`, fuera de git.
- `tools/blender/maniqui.py` parte de un cuerpo de proporciones ideales con mi estatura y lo acerca a `privado/medidas.json` según `PARECIDO` (0,35; con 1 las cumpliría todas). Lo pone de pie y relajado, le da el esqueleto (`esqueleto.py`), lo subdivide, lo parte en zonas, le da piel (`piel.py`: color, sombras de contacto y relieve) y ropa interior con grosor, y exporta `maniqui.glb`. Las imágenes y el informe de medidas quedan en `privado/salida/revision/`.
- Sitios (`tools/blender/ambientes.py -- <id>`, o `todos`): descarga el panorama comprobando su huella y lo deja en `.cache/`, fuera de git; separa el sol y las luces, hornea el desenfoque, endereza el suelo cercano en una vista desde arriba y revela todo con la misma curva que usa el visor (`NeutralToneMapping`). Las escenas propias se construyen en `ambientes/pasarela.py` y `ambientes/neon.py`.
- Pelo en el visor (`src/viewer/modelos.ts`): los materiales con recorte de transparencia se dibujan en dos pasadas, el centro opaco y luego los bordes translúcidos. Por eso el lienzo es opaco.
- Ropa (`tools/blender/prendas.py -- <id>` y `ropa/`): de las dos fotos salen los contornos, marcados a mano en `privado/ropa/marcas.json`, y con ellos un patrón de paneles. Un simulador de tela propio los cose sobre el maniquí y sobre la prenda de debajo; la caída se exporta ya resuelta, con los pesos del esqueleto para que acompañe al cuerpo. El color de la tela es uniforme: así no pasan manchas, arrugas ni la luz de la habitación.
  - Cada prenda es un módulo con sus medidas y sus adornos. Lo común está en `sudaderas.py` y `felpa.py` (patrón, caída, capucha y costuras), `cuellos.py`, `corte.py` y `pantalones.py`, `confeccion.py` (bolsillos, botones y cordones) y `arrugas.py` (las del pantalón puesto y cómo asienta el bajo).
  - En las tres primeras prendas, los estampados y bordados salen de las fotos. En las demás, todo se dibuja por código: el tejido y los pespuntes en `tramas.py`, y las letras en `rotulos.py`, con una fuente libre de `ropa/fuentes/` que solo se usa al generar.
  - Los bajos de las dos perneras y el borde de abajo de las prendas de arriba se mueven con las dos piernas, para que la tela no atraviese al andar. Donde ese borde cuelga lejos del pantalón, y junto al tiro de los pantalones, los pesos se igualan con los de la tela de alrededor: copiados tal cual harían un pico por el centro.
  - Los pantalones de `corte.py` caen sobre todo el calzado del catálogo; el del chándal, que es anterior, no lo necesita porque acaba en goma. Lo de arriba cae sobre el pantalón del chándal. Si cambia el maniquí, el calzado o ese pantalón, hay que regenerar lo que va encima. Al terminar cada prenda, `ropa/conjuntos.py` comprueba que no atraviesa a las que se llevan con ella.
- Zapatillas (`tools/blender/zapatillas.py -- <id>` y `calzado/`, un módulo por modelo): la horma se ajusta a la vez a las vistas de las dos fotos (`privado/ropa/marcas-zapatillas.json`). La textura de las primeras sale de las fotos; la de las demás se dibuja por código sobre el patrón: piezas cosidas, cantos, pespuntes y letras. La derecha es la izquierda reflejada, con los textos al derecho.
- Miniaturas (`tools/blender/miniaturas.py`): el artículo solo, sobre transparente, a partir de su modelo.
- Cada entrega se revisa con imágenes desde cuatro ángulos.

## 8. Estructura

```
public/              manifest, iconos, fuentes/, models/, thumbs/, ambientes/
src/app/             rutas: vestidor (/), armario (/ropa), outfits, ajustes, sitio, foto, comparar
src/screens/  src/components/  src/hooks/  src/utils/
src/theme/           colores de la interfaz, papel del estudio y letra a medida
src/tejido/          perchas que se mecen, hilos y reparto de etiquetas
src/estado/          almacenes de Zustand
src/ambientes/       los sitios: nombres, colores y datos
src/viewer/          visor 3D: modelos, avatar, cámara, fotos y ritmo
src/viewer/movimiento/   esqueleto y movimiento del avatar
src/viewer/ambientes/    luces, telón, suelo, reflejo, aire y transiciones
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
**IndexedDB (versión 3):** `avatar` (archivo de la cabeza), `outfits` (id, nombre, fechas, artículo por hueco, favorito, etiquetas y sitio), `portadas` (imagen y firma), `preferencias` (sitio y movimiento) y `sesion` (lo puesto y el outfit abierto).

## 9. Riesgos

| Riesgo | Mitigación |
|---|---|
| El 3D no carga bien bajo el `baseUrl` o sin conexión | Se prueba en T2 con un modelo de ejemplo, antes de modelar |
| La cabeza no se parece, sobre todo el pelo | Corregir los puntos de `puntos.json` o repetir las fotos con mejor luz |
| Se nota la unión del cuello | La cabeza comparte el borde y las normales del maniquí, y su textura acaba en la misma piel con el mismo tono |
| Las prendas se atraviesan | `hides` por zona del cuerpo y de la prenda de debajo, separación por capas y prueba de conjunto en T5 |
| El movimiento gasta batería o calienta el móvil | 30 fotogramas por segundo en reposo, resolución que se adapta y descanso tras tres minutos. Se puede apagar en Ajustes |
| La ropa atraviesa al moverse | Los movimientos en reposo son pequeños y la ropa comparte los pesos del cuerpo; las posturas se revisan con todas las prendas |
| Publicar algo personal | Todo en `privado/`, compilación desde un clon limpio, revisión antes de cada push |
| iOS borra los datos | App instalada, `persist()` y copia de seguridad |
| La web pública muestra mis proporciones | Asumido; si molesta, usar un maniquí genérico |

## 10. Más adelante

Si se quiere app nativa: la misma web como componente DOM y compilación sin firmar para instalar con Sideloadly (gratis, caduca cada 7 días).
