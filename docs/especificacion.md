# Armario digital: especificación

Estado: 1.0 **aprobada** · 21 de diciembre de 2026. Ampliada con lo pedido para la 1.1 y la 1.2 · 24 de diciembre de 2026

## 1. Objetivo

Vestir un maniquí 3D con mi estatura, unas proporciones cercanas a las mías y mi cara con las prendas reales de mi armario, y guardar outfits. Se usa en el iPhone (instalada desde Safari) y en el ordenador. Uso personal y portfolio, un solo usuario. **El catálogo es fijo en cada versión.**

## 2. Decisiones

| Tema | Decisión |
|---|---|
| Plataforma | Web instalable (PWA). Sin app nativa, sin App Store y sin licencia de Apple |
| Modelos 3D | Los crea Claude Code (modelo Opus) con scripts de Blender, a partir de fotos y medidas |
| Cara | Modelo 3D hecho en el portátil a partir de tres fotos. El archivo no se publica: se queda en mis dispositivos y se importa en la app |
| Fotos e imágenes personales | Claude Code puede verlas para modelar y revisar, lo que las envía a Anthropic. No van a ningún otro servicio |
| Aspecto | Lo más humano, realista y canónico posible, aunque se aleje un poco de mis fotos y medidas |
| Web pública | Maniquí con una cara y una piel genéricas, sin las mías. Acepto que del modelo se pueden deducir medidas mías |
| Catálogo | De 10 a 30 artículos, incluidos en la app. La 1.0.0 empezó con los 4 que tenían fotos; la 1.2.0 tiene 12: una camiseta, cuatro sudaderas, cuatro pantalones y tres zapatillas |
| Añadir artículos | Solo publicando una versión nueva |
| Datos | Outfits y cabeza en cada dispositivo, con copia de seguridad a archivo. Sin cuentas ni servidor |
| Conexión | Tras la primera carga funciona sin conexión |
| Filtros | Categoría, color, temporada, ocasión |
| Movimiento | El avatar está vivo mientras está de pie, como el personaje de un juego |
| Sitios | Catorce fondos con su propia luz, elegidos por Claude Code. Van incluidos en la app |
| Estilo | El avatar a pantalla completa y, encima, un vestidor: perchas, etiquetas cosidas con hilo y letra a medida. Pensado primero para el móvil |
| Coste | 0 € |

## 3. Alcance

**Dentro:** maniquí 3D, importar mi cabeza, catálogo con filtros, ropa, calzado, gorras, gafas, relojes y pulseras, outfits con favoritos y etiquetas, copia de seguridad, movimiento natural, sitios, fotos y comparar dos outfits.

**Fuera:** añadir o editar artículos desde la app, prueba sobre foto, app nativa, inicio de sesión, sincronización entre dispositivos, simulación de tela en tiempo real, bolsos, mochilas, cinturones, bufandas, calendario de uso, recomendaciones.

## 4. Catálogo

| Hueco | Categorías | Máximo puesto |
|---|---|---|
| Superior | camiseta, camisa, jersey, sudadera | 1 |
| Inferior | pantalón, pantalón corto, falda | 1 |
| Cuerpo entero | vestido, mono (ocupa superior e inferior) | 1 |
| Exterior | chaqueta, abrigo | 1 |
| Calzado | zapatillas, zapatos, botas, sandalias | 1 par |
| Cabeza | gorra, gorro | 1 |
| Cara | gafas de vista, gafas de sol | 1 |
| Muñeca izquierda | reloj | 1 |
| Muñeca derecha | pulsera | 1 |

**Cambios de hueco:** un artículo nuevo sustituye al que ocupa su hueco. Uno de cuerpo entero quita el superior y el inferior; poner un superior o un inferior quita el de cuerpo entero.

Cada artículo tiene: identificador, nombre, categoría, color (de 1 a 3), temporada, ocasión, modelo 3D, miniatura, zonas que tapa (del cuerpo o de la prenda de debajo) y versión en la que se añadió.

- **Temporada** (una o varias): primavera, verano, otoño, invierno.
- **Ocasión** (una o varias): casual, trabajo, formal, deporte, casa.

## 5. Historias de usuario

### HU-01. Ver mi avatar
- Lo giro 360° y hago zoom con los dedos o el ratón; un botón vuelve a la vista inicial.
- Toco una prenda, o su etiqueta, y la veo de cerca. Otra vez, y vuelvo a verlo entero.
- Sin prendas aparece con una base neutra. Sin mi cabeza importada muestra la del maniquí.

### HU-02. Explorar el catálogo
- Cuadrícula de miniaturas con filtros por categoría, color, temporada y ocasión.
- Dentro de un filtro las opciones se suman; entre filtros se cruzan.
- Estado propio cuando no hay resultados.

### HU-03. Vestir el avatar
- Tocar un artículo lo pone; tocarlo otra vez lo quita.
- Se respetan los huecos de la tabla.
- Nada atraviesa de forma apreciable a otra cosa desde ningún ángulo.
- Con gorra puesta se oculta el pelo que la atravesaría.
- Con chaqueta o abrigo se ocultan las partes de la prenda de debajo que los atravesarían.
- El reloj y la pulsera se ven también con manga larga.

### HU-04. Guardar un outfit
- Guardo la combinación con un nombre y, si quiero, etiquetas. Aparece en la lista con una foto del avatar vestido.
- Persiste al cerrar la app y al actualizarla.

### HU-05. Gestionar outfits
- Abrir, cambiar, duplicar y borrar con confirmación.
- Marcar favoritos, que salen los primeros, y poner hasta seis etiquetas. La lista se filtra por unos y otras.
- Si un artículo se retira en otra versión, el outfit se abre sin él y lo indica.

### HU-06. Importar mi cabeza
- Elijo el archivo `mi-cabeza.glb` y queda guardado en ese dispositivo.
- Si el archivo no cumple el contrato, se rechaza con un mensaje claro y se conserva lo anterior.
- Al importarla, el maniquí toma mi tono de piel en ese dispositivo.
- Puedo quitarla, y el maniquí vuelve a su tono neutro.

### HU-07. Instalar y actualizar
- En la app hay instrucciones para añadirla a la pantalla de inicio desde Safari.
- Cuando todo está descargado, la app muestra «Lista para usar sin conexión». Desde ese momento funciona en modo avión.
- Si hay una versión nueva, me avisa y actualizo con un toque.

### HU-08. Copia de seguridad
- Exporto outfits y cabeza a un archivo y los recupero en otro dispositivo o tras reinstalar.
- Restaurar reemplaza todo lo que hay en el dispositivo, tras confirmar. Si el archivo no es válido, no cambia nada.
- Las copias hechas con la 1.0 siguen valiendo.

### HU-09. Un avatar vivo
- De pie respira, cambia el peso de pierna, mira a la cámara, parpadea y de vez en cuando hace un gesto. No se repite.
- Reacciona al cambiarle la ropa y al tocarlo.
- Los pies no patinan y la ropa no se atraviesa de forma apreciable.
- Si el sistema pide menos movimiento, o lo apago en Ajustes, se queda quieto.

### HU-10. Elegir sitio
- Catorce sitios, de un estudio a una azotea o un bosque. Cada uno cambia la luz sobre la ropa, el suelo, el aire y los colores de la app.
- El elegido se recuerda, y se guarda con cada outfit.

### HU-11. Foto del outfit
- Elijo postura y formato (4:5, 9:16 o cuadrado), giro y acerco el avatar, y la comparto o la guardo.
- La puedo poner de portada del outfit.

### HU-12. Comparar
- Veo dos outfits a la vez en el mismo sitio, giran juntos y abro el que prefiera.

## 6. Requisitos no funcionales

| Área | Requisito |
|---|---|
| Rendimiento | 30 fps o más al girar en el iPhone; cambiar de artículo en menos de 1 s y sin que la imagen se pare |
| Batería | En reposo, la mitad de fotogramas. Tras tres minutos sin usarla, el avatar descansa |
| Tamaño | Descarga total ≤ 60 MB. Objetivo por artículo: ropa y calzado 1,5 MB, accesorio 0,5 MB. Máximo: ropa 3 MB, calzado 2 MB, accesorio 1 MB, sitio 1 MB (12 MB entre todos) |
| Privacidad | La app no envía datos; nada personal en el repositorio ni en la web |
| Compatibilidad | Safari en iOS 17 o posterior; Chrome, Edge y Safari de escritorio |
| Accesibilidad | Etiquetas para lectores de pantalla, áreas táctiles de 44 px, modo claro y oscuro, movimiento reducido |
| Calidad | TypeScript estricto, lint, typecheck y tests en GitHub Actions |

## 7. Qué tengo que aportar (todo en `privado/`)

- **`medidas.json`:** altura, pecho, cintura, cadera, hombros (de hueso a hueso, por la espalda), largo de brazo y de pierna, contorno de cabeza, largo de pie o talla, contorno de muñeca.
- **Cuerpo:** fotos de frente, lado y espalda con ropa ajustada.
- **Cabeza:** fotos de la cara de frente, tres cuartos y perfil (ver `docs/arquitectura.md`, apartado 5).
- **Ropa:** foto en plano por delante y por detrás, primer plano del tejido, largo y ancho.
- **Calzado:** fotos de lado, frente, arriba y suela de una zapatilla.
- **Accesorios:** fotos de frente y de lado, detalle y medidas principales.

## 8. Alcance realista

Las prendas se reconocerán por corte, color y estampado. Acompañan al cuerpo cuando se mueve, pero la tela no ondea. La cara se reconoce por su forma y por lo que sale de las fotos (los lunares, las cejas y el vello); la piel está pintada, el pelo es una aproximación, y la nuca y el lateral izquierdo no salen en ellas. Se valida con imágenes antes de construir la app.

## 9. Supuestos (corrígelos si no encajan)

1. El límite de 10 a 30 cuenta ropa, calzado y accesorios.
2. El reloj va en la muñeca izquierda y la pulsera en la derecha.
3. Las etiquetas de cada artículo las propone Claude Code y yo las reviso.
4. Los outfits no se sincronizan solos entre el iPhone y el ordenador.
