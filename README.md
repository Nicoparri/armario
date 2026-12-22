# Armario digital

Un vestidor en 3D que se instala desde el navegador. Un maniquí con mis proporciones, mi ropa de verdad convertida en modelos 3D y mis combinaciones guardadas en el propio dispositivo. Funciona sin conexión, sin cuentas y sin servidor.

## Qué hace

- **Vestir el avatar.** Se gira 360° y se acerca con los dedos, el ratón o el teclado. Tocar una prenda la pone y tocarla otra vez la quita, respetando huecos y capas: una camiseta sustituye a otra y un vestido, a camiseta y pantalón.
- **Buscar en el armario** por categoría, color, temporada y ocasión.
- **Guardar outfits**, abrirlos, renombrarlos, cambiarlos y borrarlos.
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
| Modelos | Scripts de Python para Blender |
| Publicación | GitHub Actions y GitHub Pages |

Algunas decisiones:

- **El color lo pone la ropa.** La interfaz es solo tinta y papel. El fondo del estudio y las fichas toman el tono de lo que se lleva puesto, calculado en OKLCH a luminosidad fija para que destaquen igual una camiseta negra y unas zapatillas blancas.
- **Cambiar de prenda no parpadea.** Lo anterior sigue a la vista hasta que lo nuevo está cargado, y el catálogo se abre por adelantado. Al vestir el avatar se decide de nuevo qué se ve de cada modelo, así que no queda rastro del conjunto anterior.
- **Solo se dibuja cuando algo cambia**, para no gastar batería con el avatar quieto.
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

Proyecto personal sin ánimo de lucro. Los nombres y logotipos de las prendas son de sus dueños, que no tienen relación con él. Los avisos de las librerías que usa la web se publican con ella, en `licencias.txt`.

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

- **Maniquí** (`maniqui.py`): parte de un cuerpo de MakeHuman, lo acerca a unas medidas, lo pone en pose, le da piel y ropa interior, y lo divide en zonas para poder ocultar las que tapa la ropa.
- **Cabeza** (`procesar_cabeza.py`): ajusta a la vez tres cámaras y los rasgos de la cara a los puntos marcados en las fotos, proyecta estas como textura y genera los ojos y el pelo.
- **Ropa y calzado**: a partir de una foto por delante y otra por detrás de cada prenda. La forma se ajusta al maniquí y la caída queda fija en el modelo.

Las fotos y las medidas no están en el repositorio, así que para regenerar los modelos hay que aportar unas propias.

El cuerpo base y las texturas de piel y ojos son recursos CC0 de [MakeHuman](http://www.makehumancommunity.org/).
