import {
  Color,
  DataTexture,
  DataUtils,
  HalfFloatType,
  LinearFilter,
  PMREMGenerator,
  RGBAFormat,
  SphericalHarmonics3,
  type Texture,
  type Vector3,
  type WebGLCubeRenderTarget,
  type WebGLRenderer,
} from 'three';

import { panoramaADireccion } from './proyeccion';

/** three pone el centro del panorama en +X; aquí está en −Z. */
export const GIRO_DEL_ENTORNO = Math.PI / 2;

/** Panorama lineal en coma flotante de 16 bits, con la fila de arriba primero. */
export type Panorama = { width: number; height: number; data: Uint16Array };

/** Resume el panorama en nueve colores: suficiente para una luz tan repartida. */
export function resumir({ width, height, data }: Panorama): SphericalHarmonics3 {
  const resumen = new SphericalHarmonics3();
  const base = new Array<number>(9).fill(0);
  const color = new Color();
  for (let fila = 0; fila < height; fila++) {
    const v = 1 - (fila + 0.5) / height;
    // Cerca de los polos cada píxel abarca menos cielo.
    const angulo = ((2 * Math.PI ** 2) / (width * height)) * Math.cos((v - 0.5) * Math.PI);
    for (let columna = 0; columna < width; columna++) {
      const i = (fila * width + columna) * 4;
      color.setRGB(
        DataUtils.fromHalfFloat(data[i]),
        DataUtils.fromHalfFloat(data[i + 1]),
        DataUtils.fromHalfFloat(data[i + 2]),
      );
      SphericalHarmonics3.getBasisAt(panoramaADireccion((columna + 0.5) / width, v), base);
      resumen.coefficients.forEach((suma, k) => {
        suma.x += color.r * base[k] * angulo;
        suma.y += color.g * base[k] * angulo;
        suma.z += color.b * base[k] * angulo;
      });
    }
  }
  return resumen;
}

/** La luz que llega de todas partes, preparada para los materiales y resumida para hacer cuentas. */
export class Entorno {
  private destino: WebGLCubeRenderTarget | null = null;
  armonicos = new SphericalHarmonics3();

  constructor(
    private readonly renderer: WebGLRenderer,
    panorama: Panorama,
  ) {
    this.pintar(panorama);
  }

  get textura(): Texture {
    return this.destino!.texture;
  }

  /** Cambia la luz sin cambiar de textura: la escena que la usa no se entera. */
  pintar(panorama: Panorama) {
    const { width, height, data } = panorama;
    const imagen = new DataTexture(data, width, height, RGBAFormat, HalfFloatType);
    imagen.minFilter = imagen.magFilter = LinearFilter;
    imagen.flipY = true;
    imagen.needsUpdate = true;
    const generador = new PMREMGenerator(this.renderer);
    this.destino = generador.fromEquirectangular(imagen, this.destino);
    generador.dispose();
    imagen.dispose();
    this.armonicos = resumir(panorama);
  }

  liberar() {
    this.destino?.dispose();
  }
}

/** Panorama calculado: `luz` dice cuánta llega desde cada dirección. */
export function calcularPanorama(luz: (direccion: Vector3, color: Color) => void): Panorama {
  const [width, height] = [256, 128];
  const data = new Uint16Array(width * height * 4);
  const color = new Color();
  for (let fila = 0; fila < height; fila++) {
    for (let columna = 0; columna < width; columna++) {
      const v = 1 - (fila + 0.5) / height;
      luz(panoramaADireccion((columna + 0.5) / width, v), color.setRGB(0, 0, 0));
      const valores = [color.r, color.g, color.b, 1].map((x) => DataUtils.toHalfFloat(x));
      data.set(valores, (fila * width + columna) * 4);
    }
  }
  return { width, height, data };
}
