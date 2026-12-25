# Armario digital

Un vestidor en 3D que se instala desde el navegador. Un maniquí con mis proporciones, mi ropa de verdad convertida en modelos 3D y mis combinaciones guardadas en el propio dispositivo. Funciona sin conexión, sin cuentas y sin servidor.

![Cinco pantallas de la app: el avatar en el vestidor, con una etiqueta atada a cada prenda; la elección de sitio, en un bosque de otoño; la lista de outfits; una foto entre arcos de neón; y dos outfits comparados en la playa](docs/portada.webp)

## Qué hace

- **Vestir el avatar.** Se gira 360° y se acerca con los dedos, el ratón o el teclado. Tocar una prenda la pone y tocarla otra vez la quita, respetando huecos y capas: una camiseta sustituye a otra y un vestido, a camiseta y pantalón.
- **Un avatar vivo.** Respira, cambia el peso de pierna, mira a quien lo mira, parpadea y reacciona a lo que se le pone, como el personaje de un juego.
- **Catorce sitios**, de un estudio a una azotea, un andén o un bosque en otoño. Cada uno trae su luz, su suelo, su aire y los colores de la interfaz.
- **Buscar en el armario** por categoría, color, temporada y ocasión.
- **Guardar outfits** con favoritos, etiquetas y una foto del avatar vestido; duplicarlos, y **comparar dos** en el mismo sitio.
- **Hacer fotos**, eligiendo postura y formato, para compartirlas o guardarlas.
- **Ponerle mi cara.** Una cabeza en 3D, hecha a partir de tres fotos, se importa en cada dispositivo. La web pública lleva una genérica.
- **Copia de seguridad** en un solo archivo, para cambiar de móvil o reinstalar.
- **Uso sin conexión** en iPhone y ordenador, con aviso cuando hay una versión nueva.

## Cómo funciona

| Parte | Tecnología |
|---|---|
| Aplicación | Expo SDK 58 (solo web), Expo Router, React 19, TypeScript estricto |
| 3D | three.js con React Three Fiber |
| Interfaz | HTML y CSS Modules, sin librería de componentes |
| Datos | IndexedDB en el dispositivo, estado con Zustand |
| Sin conexión | Service worker generado con Workbox |
| Modelos y sitios | Scripts de Python para Blender |
| Publicación | GitHub Actions y GitHub Pages |

Algunas decisiones:

- **El movimiento se calcula, no está grabado.** Respiración, equilibrio, cambio de peso, mirada, gestos y lo que llega tarde se suman en cada fotograma, con los pies clavados en el suelo. No es un bucle, pero la misma semilla da siempre los mismos movimientos: así se puede probar.
- **Los sitios no son fotos de fondo.** Un panorama HDR se proyecta sobre el suelo y una envolvente, así que hay perspectiva al girar, y su misma luz ilumina la ropa. El desenfoque va horneado en la imagen: sin posproceso, para no castigar al móvil.
- **El color lo pone el sitio**, y en el estudio la ropa. Todos los de la interfaz salen de dos, en OKLCH, y un test comprueba el contraste en cada uno.
- **Letra a medida.** Una tipografía variable se ensancha o se estrecha para que cada nombre llene justo su etiqueta.
- **La piel no es plástico.** Tiene su propio sombreado: el borde de las sombras es cálido, la luz no se cuela en los huecos y a contraluz enciende las orejas.
- **Cambiar de prenda no parpadea ni para la imagen.** Lo anterior sigue a la vista hasta que lo nuevo está cargado y preparado en la tarjeta gráfica, poco a poco.
- **Cuida la batería.** En reposo dibuja la mitad de fotogramas, adapta la resolución al dispositivo y se detiene si nadie lo usa.
- **Un contrato para los modelos.** Unidades, nodos, zonas del cuerpo, anclas y peso están escritos en un documento, y los tests abren cada archivo para comprobarlo.
- **Restaurar es todo o nada.** La copia se valida entera antes de tocar los datos y se escribe en una sola transacción.

El detalle está en [docs/arquitectura.md](docs/arquitectura.md) y los requisitos, en [docs/especificacion.md](docs/especificacion.md).

## Privacidad

El repositorio y la web son públicos; mis fotos, mis medidas y mi cara, no.

- Lo personal vive en una carpeta que git ignora. La compilación se detiene si la cabeza, las medidas, una copia de seguridad o esa carpeta aparecen en la web exportada.
- La cabeza se importa a mano y no sale del dispositivo.
- La web publicada lleva una política de contenido que le impide conectarse a otros sitios. No hay analítica, fuentes externas ni CDN.
- El maniquí público tiene una cara y un tono de piel genéricos. De sus proporciones sí se pueden deducir medidas: está asumido.

## Marcas y licencias

Proyecto personal sin ánimo de lucro. Los nombres y logotipos de las prendas son de sus dueños, que no tienen relación con él. Los avisos de las librerías que usa la web se publican con ella, en `licencias.txt`. La tipografía es [Anybody](https://github.com/Etcetera-Type-Co/Anybody), con licencia SIL Open Font.

## Desarrollo

Hace falta Node 22.13 o posterior, o 24.3 o posterior.

```bash
npm ci
npm start            # servidor de desarrollo
npm run lint
npm run typecheck
npm test
npm run doctor
npm run build        # exporta la web a dist/ con el service worker
```

La publicación se lanza a mano desde GitHub Actions y repite antes todas las comprobaciones.

## Cómo se generan los modelos

Todo sale de los scripts de `tools/blender/`, con Blender sin interfaz:

```bash
blender --background --factory-startup --python tools/blender/<script>.py
```

A los de ropa, calzado y sitios se les dice cuál al final: `-- <id>`.

- **Maniquí** (`maniqui.py`): parte de un cuerpo de MakeHuman, lo acerca a unas medidas, lo pone en pose, le da piel y ropa interior, y lo divide en zonas para poder ocultar las que tapa la ropa.
- **Cabeza** (`procesar_cabeza.py`): ajusta a la vez tres cámaras y los rasgos de una cara media a los puntos marcados en las fotos, la esculpe, pinta la piel con los lunares, el vello y el tono que se ven en ellas, y genera los ojos y el pelo.
- **Ropa y calzado** (`prendas.py` y `zapatillas.py`): a partir de una foto por delante y otra por detrás de cada prenda. Un simulador de tela la cose sobre el maniquí, y comparte su esqueleto para moverse con él.
- **Sitios** (`ambientes.py`): separa las luces de un panorama HDR, hornea el desenfoque de objetivo y mide la luz que le toca al avatar. La pasarela y el neón se modelan y se calculan enteros con Cycles.

Las fotos y las medidas no están en el repositorio, así que para regenerar los modelos hay que aportar unas propias.

El cuerpo base y las texturas de piel y ojos son recursos CC0 de [MakeHuman](http://www.makehumancommunity.org/), y los panoramas, de [Poly Haven](https://polyhaven.com/), también CC0. La cara media sale de [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit), del USC Institute for Creative Technologies, con licencia MIT. Las letras de dos sudaderas son de [Libre Bodoni](https://github.com/googlefonts/Libre-Bodoni), con licencia SIL Open Font.
