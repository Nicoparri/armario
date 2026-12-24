import type { DatosDeAire } from './aire';

/** Lo que no se mide en el panorama: cómo se quiere ver al avatar en cada sitio. */
export type Acabado = {
  /** Luz que recibe, como poco, lo que mira a la cámara. */
  relleno: number;
  /** La de detrás, que separa la silueta del fondo. */
  contraluz: number;
  /** Lo que se abre un reflejo en el suelo, en radianes: 0 es un espejo. */
  rugosidad: number;
  /** El reflejo del sitio no viene en la imagen del suelo: hay que calcularlo. */
  reflejaSitio: boolean;
  /** Lo que flota o cae. */
  aire: DatosDeAire[];
};

const NORMAL: Acabado = {
  relleno: 1.9,
  contraluz: 0.8,
  rugosidad: 0.1,
  reflejaSitio: false,
  aire: [],
};

const polvo = (cantidad: number, color: DatosDeAire['color']): DatosDeAire => ({
  tipo: 'polvo',
  cantidad,
  tamano: 0.0015,
  zona: [5, 3.2, 6],
  color,
  viento: [0.03, 0.01],
});

const PROPIOS: Record<string, Partial<Acabado>> = {
  loft: { relleno: 2, aire: [polvo(420, [5, 4.1, 3])] },
  pasarela: {
    relleno: 1.7,
    contraluz: 1.6,
    rugosidad: 0.05,
    reflejaSitio: true,
    aire: [
      {
        tipo: 'destellos',
        cantidad: 60,
        tamano: 0.55,
        zona: [3, 1.15, 30],
        color: [7, 7.4, 8],
        ritmo: 4,
      },
    ],
  },
  neon: {
    relleno: 2.2,
    contraluz: 1.4,
    rugosidad: 0.07,
    reflejaSitio: true,
    aire: [
      {
        tipo: 'vapor',
        cantidad: 16,
        tamano: 1,
        zona: [4.4, 2.6, 4.4],
        color: [0.5, 0.3, 0.62],
        viento: [0.05, 0.02],
      },
    ],
  },
  plaza: { relleno: 2.3 },
  callejon: { relleno: 2.1, aire: [polvo(260, [4, 3.2, 2.2])] },
  azotea: { relleno: 1.7, contraluz: 1.2 },
  noche: {
    relleno: 1.5,
    contraluz: 1.3,
    rugosidad: 0.09,
    aire: [
      {
        tipo: 'lluvia',
        cantidad: 1500,
        tamano: 0.0011,
        zona: [8, 5, 8],
        color: [1.5, 1.35, 1.1],
        viento: [0.5, 0.15],
      },
      {
        tipo: 'salpicaduras',
        cantidad: 640,
        tamano: 0.0016,
        zona: [5, 1, 5],
        color: [1.2, 1.1, 0.95],
      },
    ],
  },
  metro: { relleno: 2 },
  otono: {
    relleno: 2.4,
    contraluz: 1,
    aire: [
      {
        tipo: 'hojas',
        cantidad: 70,
        tamano: 0.034,
        zona: [5.5, 4.6, 7],
        color: [1, 1, 1],
        viento: [0.12, 0.05],
      },
      polvo(260, [4, 3.1, 1.7]),
    ],
  },
  nieve: {
    relleno: 2.1,
    aire: [
      {
        tipo: 'nieve',
        cantidad: 9000,
        tamano: 0.0066,
        zona: [9, 4.8, 11],
        color: [1.2, 1.26, 1.36],
        viento: [0.16, 0.05],
      },
    ],
  },
  playa: { relleno: 2.5, contraluz: 2.4 },
  navidad: {
    relleno: 1.5,
    contraluz: 1.3,
    aire: [
      {
        tipo: 'nieve',
        cantidad: 7000,
        tamano: 0.0066,
        zona: [9, 4.8, 11],
        color: [1.3, 1.15, 0.98],
        viento: [0.05, 0.02],
      },
    ],
  },
};

export const acabadoDe = (id: string): Acabado => ({ ...NORMAL, ...PROPIOS[id] });
