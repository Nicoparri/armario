import {
  LinearMipmapLinearFilter,
  RepeatWrapping,
  SRGBColorSpace,
  Texture,
  type WebGLRenderer,
} from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';

import type { Panorama } from './entorno';

async function pedir(url: string, senal?: AbortSignal): Promise<Response> {
  const respuesta = await fetch(url, { signal: senal });
  if (!respuesta.ok) throw new Error(`No se ha podido abrir ${url} (${respuesta.status})`);
  return respuesta;
}

/** Descomprime la imagen aparte, sin parar la página; con lo que haya si el navegador es antiguo. */
async function descomprimir(datos: Blob): Promise<ImageBitmap | HTMLImageElement> {
  try {
    // El alfa del suelo es su brillo: multiplicarlo oscurecería los charcos.
    return await createImageBitmap(datos, {
      premultiplyAlpha: 'none',
      colorSpaceConversion: 'none',
    });
  } catch {
    const imagen = new Image();
    imagen.src = URL.createObjectURL(datos);
    try {
      await imagen.decode();
      return imagen;
    } finally {
      URL.revokeObjectURL(imagen.src);
    }
  }
}

/** La deja ya en la tarjeta gráfica: si no, el primer fotograma se pararía a subirla. */
export async function cargarImagen(
  renderer: WebGLRenderer,
  url: string,
  senal?: AbortSignal,
): Promise<Texture> {
  const imagen = await descomprimir(await (await pedir(url, senal)).blob());
  senal?.throwIfAborted();
  const textura = new Texture(imagen);
  textura.colorSpace = SRGBColorSpace;
  textura.minFilter = LinearMipmapLinearFilter;
  textura.wrapS = RepeatWrapping;
  // Un `ImageBitmap` no se puede volcar al subirlo: la primera fila es siempre la de arriba.
  textura.flipY = false;
  textura.generateMipmaps = true;
  textura.anisotropy = 8;
  textura.needsUpdate = true;
  renderer.initTexture(textura);
  // Ya no hace falta en la memoria de la página, y son decenas de megas.
  if ('close' in imagen) imagen.close();
  return textura;
}

export async function cargarPanorama(url: string, senal?: AbortSignal): Promise<Panorama> {
  const datos = await (await pedir(url, senal)).arrayBuffer();
  const { width, height, data } = new HDRLoader().parse(datos) as Panorama;
  return { width, height, data };
}
