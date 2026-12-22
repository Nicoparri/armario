import { MathUtils, type PerspectiveCamera } from 'three';

/** Desde dónde se mira al avatar. `zoom` 1 lo muestra entero en cualquier pantalla. */
export type Vista = { azimut: number; polar: number; zoom: number; altura: number };

/** Hueco que ocupa el avatar, en metros, y la forma del lienzo. */
export type Encuadre = { suelo: number; alto: number; ancho: number; aspecto: number };

export const CAMPO_DE_VISION = 25;
const TANGENTE = Math.tan(MathUtils.degToRad(CAMPO_DE_VISION) / 2);
const MARGEN = 1.04;
const ZOOM_MINIMO = 0.75;
/** Más cerca, la cámara entraría en las manos al girar. */
const DISTANCIA_MINIMA = 0.95;
const POLAR_MINIMO = MathUtils.degToRad(35);
/** Un poco por debajo de la horizontal, sin llegar nunca al suelo. */
const POLAR_MAXIMO = MathUtils.degToRad(94);

const centroDe = ({ suelo, alto }: Encuadre) => suelo + alto / 2;

export const vistaInicial = (encuadre: Encuadre): Vista => ({
  azimut: 0,
  polar: MathUtils.degToRad(88),
  zoom: 1,
  altura: centroDe(encuadre),
});

const distanciaCompleta = ({ alto, ancho, aspecto }: Encuadre) =>
  (Math.max(alto, ancho / aspecto) / 2 / TANGENTE) * MARGEN;

const distancia = (zoom: number, encuadre: Encuadre) => distanciaCompleta(encuadre) / zoom;

/** Mitad de la altura que se ve en el plano del avatar. */
const mitadVisible = (zoom: number, encuadre: Encuadre) => distancia(zoom, encuadre) * TANGENTE;

/** Impide meterse dentro, pasar bajo el suelo o perder de vista al avatar. */
export function limitar(vista: Vista, encuadre: Encuadre): Vista {
  const zoomMaximo = distanciaCompleta(encuadre) / DISTANCIA_MINIMA;
  const zoom = MathUtils.clamp(vista.zoom, ZOOM_MINIMO, zoomMaximo);
  // Con el avatar entero no hay adónde ir; cuanto más cerca, más se puede subir o bajar.
  const recorrido = (encuadre.alto / 2) * Math.max(0, 1 - 1 / zoom);
  const centro = centroDe(encuadre);
  return {
    azimut: vista.azimut,
    polar: MathUtils.clamp(vista.polar, POLAR_MINIMO, POLAR_MAXIMO),
    zoom,
    altura: MathUtils.clamp(vista.altura, centro - recorrido, centro + recorrido),
  };
}

/** Una vuelta entera es algo más que cruzar el lienzo. `dx` y `dy`, en alturas de lienzo. */
export const girar = (vista: Vista, dx: number, dy: number): Vista => ({
  ...vista,
  azimut: vista.azimut - dx * 5,
  polar: vista.polar - dy * 2.5,
});

/** Sube o baja sin girar, para que el punto tocado siga al dedo. */
export const desplazar = (vista: Vista, dy: number, encuadre: Encuadre): Vista => ({
  ...vista,
  altura: vista.altura + dy * 2 * mitadVisible(vista.zoom, encuadre),
});

/** Acerca hacia la altura señalada. `puntero` va de -1 (abajo) a 1 (arriba). */
export function acercar(vista: Vista, factor: number, puntero: number, encuadre: Encuadre): Vista {
  const { zoom } = limitar({ ...vista, zoom: vista.zoom * factor }, encuadre);
  const cambio = mitadVisible(vista.zoom, encuadre) - mitadVisible(zoom, encuadre);
  return { ...vista, zoom, altura: vista.altura + puntero * cambio };
}

/** Acerca hasta `zoom` y deja en el centro la altura señalada. */
export const enfocar = (vista: Vista, zoom: number, puntero: number, encuadre: Encuadre): Vista => ({
  ...vista,
  zoom,
  altura: vista.altura + puntero * mitadVisible(vista.zoom, encuadre),
});

/** Vuelve al frente por el camino más corto, sin deshacer vueltas completas. */
export function volver(vista: Vista, encuadre: Encuadre): Vista {
  const vueltas = Math.round(vista.azimut / (2 * Math.PI));
  return { ...vistaInicial(encuadre), azimut: vueltas * 2 * Math.PI };
}

const CLAVES = ['azimut', 'polar', 'zoom', 'altura'] as const;

/** Acerca la vista actual a la deseada; devuelve la deseada cuando ya no se nota la diferencia. */
export function suavizar(actual: Vista, deseada: Vista, segundos: number): Vista {
  if (CLAVES.every((clave) => Math.abs(deseada[clave] - actual[clave]) < 5e-4)) return deseada;
  const avance = 1 - Math.exp(-segundos * 14);
  const mezcla = { ...actual };
  for (const clave of CLAVES) mezcla[clave] += (deseada[clave] - actual[clave]) * avance;
  return mezcla;
}

export function colocarCamara(camara: PerspectiveCamera, vista: Vista, encuadre: Encuadre) {
  const lejos = distancia(vista.zoom, encuadre);
  camara.position
    .setFromSphericalCoords(lejos, vista.polar, vista.azimut)
    .setY(vista.altura + lejos * Math.cos(vista.polar));
  camara.fov = CAMPO_DE_VISION;
  camara.aspect = encuadre.aspecto;
  camara.near = 0.05;
  camara.far = 60;
  camara.lookAt(0, vista.altura, 0);
  camara.updateProjectionMatrix();
  camara.updateMatrixWorld();
}
