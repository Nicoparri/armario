import { MathUtils, type PerspectiveCamera } from 'three';

/** Desde dónde se mira. `zoom` 1 muestra el motivo entero en cualquier pantalla. */
export type Vista = { azimut: number; polar: number; zoom: number; altura: number };

/** Hueco que ocupa lo que se mira, en metros. */
export type Motivo = { suelo: number; alto: number; ancho: number };

/** El motivo y la forma de la ventana por la que se ve. */
export type Encuadre = Motivo & { aspecto: number };

/** Lo que tapan los paneles por cada lado del lienzo, en píxeles. */
export type Margenes = { arriba: number; derecha: number; abajo: number; izquierda: number };

export type Medida = { ancho: number; alto: number };

/** Parte del lienzo que queda a la vista: su centro y su tamaño. */
export type Ventana = Medida & { x: number; y: number };

export const SIN_MARGENES: Margenes = { arriba: 0, derecha: 0, abajo: 0, izquierda: 0 };

/** Ángulo que ocupa el avatar de cuerpo entero: el de un objetivo corto de retrato. */
const CAMPO_DE_VISION = 28;
const TANGENTE = Math.tan(MathUtils.degToRad(CAMPO_DE_VISION) / 2);
const MARGEN = 1.04;
const ZOOM_MINIMO = 0.75;
/** Más cerca, la cámara entraría en las manos al girar. */
const DISTANCIA_MINIMA = 0.95;
/** Más lejos se saldría de los sitios pequeños: a partir de ahí, abre el ángulo. */
const DISTANCIA_MAXIMA = 4.8;
const POLAR_MINIMO = MathUtils.degToRad(35);
/** Un poco por debajo de la horizontal, sin llegar nunca al suelo. */
const POLAR_MAXIMO = MathUtils.degToRad(94);
const ALTURA_MINIMA = 0.15;
/** Con menos ventana, el avatar sería diminuto: es mejor que un panel lo tape un poco. */
const PARTE_MINIMA = { ancho: 0.2, alto: 0.4 };

const centroDe = ({ suelo, alto }: Motivo) => suelo + alto / 2;

export const vistaInicial = (motivo: Motivo): Vista => ({
  azimut: 0,
  polar: MathUtils.degToRad(86),
  zoom: 1,
  altura: centroDe(motivo),
});

export function ventanaDe({ ancho, alto }: Medida, margenes: Margenes): Ventana {
  const { arriba, derecha, abajo, izquierda } = margenes;
  const libre = {
    ancho: Math.max(ancho - izquierda - derecha, ancho * PARTE_MINIMA.ancho),
    alto: Math.max(alto - arriba - abajo, alto * PARTE_MINIMA.alto),
  };
  return { x: izquierda + libre.ancho / 2, y: arriba + libre.alto / 2, ...libre };
}

/** Mitad de la altura que se ve por la ventana, en metros y a la distancia del avatar. */
const mitadVisible = (zoom: number, { alto, ancho, aspecto }: Encuadre) =>
  ((Math.max(alto, ancho / aspecto) / 2) * MARGEN) / zoom;

const distancia = (zoom: number, encuadre: Encuadre) =>
  Math.min(mitadVisible(zoom, encuadre) / TANGENTE, DISTANCIA_MAXIMA);

/** Impide meterse dentro, pasar bajo el suelo o perder de vista al avatar. */
export function limitar(vista: Vista, encuadre: Encuadre): Vista {
  const zoomMaximo = mitadVisible(1, encuadre) / TANGENTE / DISTANCIA_MINIMA;
  const zoom = MathUtils.clamp(vista.zoom, ZOOM_MINIMO, zoomMaximo);
  // Con el avatar entero no hay adónde ir; cuanto más cerca, más se puede subir o bajar.
  const recorrido = (encuadre.alto / 2) * Math.max(0, 1 - 1 / zoom ** 2);
  const centro = centroDe(encuadre);
  const altura = MathUtils.clamp(vista.altura, centro - recorrido, centro + recorrido);
  const alRas = Math.acos(Math.max(-1, (ALTURA_MINIMA - altura) / distancia(zoom, encuadre)));
  const polar = MathUtils.clamp(vista.polar, POLAR_MINIMO, Math.min(POLAR_MAXIMO, alRas));
  return { azimut: vista.azimut, polar, zoom, altura };
}

/** Una vuelta entera es algo más que cruzar el lienzo. `dx` y `dy`, en alturas de ventana. */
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

/** Partes del cuerpo a las que se puede acercar la cámara. Todo, en partes de lo que mide entero. */
export const ZONAS = {
  cabeza: { centro: 0.87, alto: 0.24, ancho: 0.2, polar: 88 },
  // Con la cabeza entera y hasta por debajo de la prenda más larga.
  torso: { centro: 0.685, alto: 0.54, ancho: 0.38, polar: 86 },
  piernas: { centro: 0.33, alto: 0.6, ancho: 0.34, polar: 84 },
  pies: { centro: 0.075, alto: 0.24, ancho: 0.32, polar: 70 },
  muneca: { centro: 0.5, alto: 0.34, ancho: 0.38, polar: 84 },
} as const;
export type Zona = keyof typeof ZONAS;

/** Enseña una parte del cuerpo, desde donde se esté mirando. */
export function mirarZona(vista: Vista, zona: Zona, encuadre: Encuadre): Vista {
  const { centro, alto, ancho, polar } = ZONAS[zona];
  const { suelo, alto: entero } = encuadre;
  const parte = { ...encuadre, alto: alto * entero, ancho: ancho * entero };
  return {
    azimut: vista.azimut,
    polar: MathUtils.degToRad(polar),
    zoom: mitadVisible(1, encuadre) / mitadVisible(1, parte),
    altura: suelo + centro * entero,
  };
}

/** Vuelve al frente por el camino más corto, sin deshacer vueltas completas. */
export function volver(vista: Vista, motivo: Motivo): Vista {
  const vueltas = Math.round(vista.azimut / (2 * Math.PI));
  return { ...vistaInicial(motivo), azimut: vueltas * 2 * Math.PI };
}

/**
 * Acerca unos valores a los deseados. Devuelve los deseados, los mismos, cuando ya no se nota la
 * diferencia. `ritmo`: cuanto mayor, antes llega.
 */
export function suavizar<T extends Record<string, number>>(
  actual: T,
  deseado: T,
  segundos: number,
  { ritmo, tolerancia }: { ritmo: number; tolerancia: number },
): T {
  const claves = Object.keys(deseado) as (keyof T)[];
  if (claves.every((clave) => Math.abs(deseado[clave] - actual[clave]) < tolerancia)) return deseado;
  const avance = 1 - Math.exp(-segundos * ritmo);
  const mezcla = { ...actual };
  for (const clave of claves) {
    mezcla[clave] = (actual[clave] + (deseado[clave] - actual[clave]) * avance) as T[keyof T];
  }
  return mezcla;
}

/**
 * Coloca la cámara para que el avatar quede en el centro de la ventana. El resto del lienzo enseña lo
 * que hay alrededor, sin deformarlo: es la misma imagen, más grande.
 */
export function colocarCamara(
  camara: PerspectiveCamera,
  vista: Vista,
  encuadre: Encuadre,
  lienzo: Medida,
  ventana: Ventana,
) {
  const mitad = mitadVisible(vista.zoom, encuadre);
  const lejos = distancia(vista.zoom, encuadre);
  camara.position
    .setFromSphericalCoords(lejos, vista.polar, vista.azimut)
    .setY(vista.altura + lejos * Math.cos(vista.polar));
  camara.lookAt(0, vista.altura, 0);
  camara.fov = MathUtils.radToDeg(2 * Math.atan(((mitad / lejos) * lienzo.alto) / ventana.alto));
  camara.near = 0.05;
  camara.far = 60;
  const { ancho, alto } = lienzo;
  camara.setViewOffset(ancho, alto, ancho / 2 - ventana.x, alto / 2 - ventana.y, ancho, alto);
  camara.updateMatrixWorld();
}
