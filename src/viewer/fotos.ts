import type { PerspectiveCamera, Scene, WebGLRenderer } from 'three';

import type { EscenaAmbiente } from './ambientes/contrato';
import { crearDestinoDePantalla } from './ambientes/pases';
import type { Medida } from './orbita';

/** Se pinta al doble y se reduce: así los bordes del pelo salen más finos que en la pantalla. */
const DETALLE = 2;
/** Safari no sabe guardar WebP. */
const FORMATO = 'image/jpeg';

type Toma = {
  renderer: WebGLRenderer;
  escena: Scene;
  camara: PerspectiveCamera;
  ambiente: EscenaAmbiente;
};

function crearLienzo({ ancho, alto }: Medida) {
  const lienzo = document.createElement('canvas');
  lienzo.width = ancho;
  lienzo.height = alto;
  return lienzo;
}

/** La tarjeta gráfica da las filas de abajo arriba. */
function componer(puntos: Uint8ClampedArray<ArrayBuffer>, grande: Medida, medida: Medida) {
  // Donde hay bordes translúcidos, como en el pelo, la imagen también lo es, y saldría oscura.
  for (let i = 3; i < puntos.length; i += 4) puntos[i] = 255;
  const entero = crearLienzo(grande);
  entero.getContext('2d')!.putImageData(new ImageData(puntos, grande.ancho, grande.alto), 0, 0);
  const foto = crearLienzo(medida);
  const dibujo = foto.getContext('2d', { alpha: false })!;
  dibujo.imageSmoothingQuality = 'high';
  dibujo.scale(1, -1);
  dibujo.drawImage(entero, 0, 0, medida.ancho, -medida.alto);
  // Safari tarda en soltar la memoria de un lienzo que ya no se usa si no se vacía.
  entero.width = entero.height = 0;
  return foto;
}

/**
 * Pinta la escena en una imagen, sin que se vea en la pantalla. Todo lo que mira a la escena ocurre
 * antes de la primera espera: quien llama puede cambiarla en cuanto recibe la promesa.
 */
export async function fotografiar(
  { renderer, escena, camara, ambiente }: Toma,
  medida: Medida,
  calidad: number,
): Promise<Blob> {
  const grande = { ancho: medida.ancho * DETALLE, alto: medida.alto * DETALLE };
  const destino = crearDestinoDePantalla(grande.ancho, grande.alto);
  let leidos: Promise<unknown>;
  const puntos = new Uint8ClampedArray(grande.ancho * grande.alto * 4);
  try {
    renderer.setRenderTarget(destino);
    ambiente.preparar({ renderer, escena, camara });
    renderer.render(escena, camara);
    leidos = renderer.readRenderTargetPixelsAsync(destino, 0, 0, grande.ancho, grande.alto, puntos);
  } finally {
    renderer.setRenderTarget(null);
  }
  try {
    await leidos;
  } finally {
    destino.dispose();
  }
  // iOS puede quitarle la tarjeta gráfica a la app: entonces no hay error, pero la foto saldría negra.
  if (renderer.getContext().isContextLost()) throw new Error('Se ha perdido el contexto WebGL');
  const lienzo = componer(puntos, grande, medida);
  const foto = await new Promise<Blob | null>((seguir) => lienzo.toBlob(seguir, FORMATO, calidad));
  lienzo.width = lienzo.height = 0;
  if (!foto) throw new Error('El navegador no ha podido guardar la imagen');
  return foto;
}
