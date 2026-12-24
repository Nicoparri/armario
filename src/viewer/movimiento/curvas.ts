/** Azar repetible (mulberry32): la misma semilla da siempre los mismos movimientos. */
export function azar(semilla: number): () => number {
  let estado = semilla >>> 0;
  return () => {
    estado = (estado + 0x6d2b79f5) >>> 0;
    let n = Math.imul(estado ^ (estado >>> 15), estado | 1);
    n ^= n + Math.imul(n ^ (n >>> 7), n | 61);
    return ((n ^ (n >>> 14)) >>> 0) / 2 ** 32;
  };
}

/** Vaivén suave, entre -1 y 1, que no parece repetirse. `fase` separa unos de otros. */
export function vaiven(segundos: number, periodo: number, fase: number): number {
  const a = (2 * Math.PI * segundos) / periodo;
  return (
    0.5 * Math.sin(a + fase * 1.7) +
    0.3 * Math.sin(a * 1.618 + fase * 4.1) +
    0.2 * Math.sin(a * 0.382 + fase * 2.9)
  );
}

const acotar = (u: number) => Math.min(1, Math.max(0, u));

/** De 0 a 1 sin tirones: arranca y frena como un gesto humano (mínima sacudida). */
export function suave(u: number): number {
  const t = acotar(u);
  return t * t * t * (t * (6 * t - 15) + 10);
}

/** Momento, en segundos, y valor. */
export type Clave = readonly [number, number];

/**
 * Curva suave por unas claves, sin pasarse de ninguna. Antes de la primera y después de la última
 * se queda quieta.
 */
export function recorrer(claves: readonly Clave[], segundos: number): number {
  const ultima = claves.length - 1;
  if (segundos <= claves[0][0]) return claves[0][1];
  if (segundos >= claves[ultima][0]) return claves[ultima][1];
  const i = claves.findIndex(([momento]) => momento > segundos) - 1;
  const [[t0, a], [t1, b]] = [claves[i], claves[i + 1]];
  const largo = t1 - t0;
  const u = (segundos - t0) / largo;
  const [sale, llega] = [pendiente(claves, i), pendiente(claves, i + 1)];
  return (
    a * (1 + 2 * u) * (1 - u) ** 2 +
    sale * largo * u * (1 - u) ** 2 +
    b * u * u * (3 - 2 * u) +
    llega * largo * u * u * (u - 1)
  );
}

/** Cero en los extremos y donde cambia de sentido; si no, la media armónica de los dos tramos. */
function pendiente(claves: readonly Clave[], i: number): number {
  if (i === 0 || i === claves.length - 1) return 0;
  const [antes, aqui, despues] = [claves[i - 1], claves[i], claves[i + 1]];
  const llega = (aqui[1] - antes[1]) / (aqui[0] - antes[0]);
  const sale = (despues[1] - aqui[1]) / (despues[0] - aqui[0]);
  return llega * sale <= 0 ? 0 : (2 * llega * sale) / (llega + sale);
}

/** Muelle amortiguado que persigue un valor: lo que cuelga llega tarde y se pasa un poco. */
export class Muelle {
  valor = 0;
  private velocidad = 0;

  /** `frecuencia` en oscilaciones por segundo; con `freno` 1, el máximo, no se pasa. */
  constructor(
    private readonly frecuencia: number,
    private readonly freno: number,
  ) {}

  /**
   * Con la solución exacta. Sumando pasos, un muelle rápido se dispara con pocos fotogramas: los ojos
   * daban vueltas en un móvil en reposo, que va a 30 por segundo.
   */
  seguir(meta: number, segundos: number): number {
    const { velocidad, freno } = this;
    const w = 2 * Math.PI * this.frecuencia;
    const oscila = w * Math.sqrt(1 - freno * freno);
    const falta = this.valor - meta;
    const queda = Math.exp(-freno * w * segundos);
    const coseno = Math.cos(oscila * segundos);
    const seno = oscila ? Math.sin(oscila * segundos) / oscila : segundos;
    this.valor = meta + queda * (falta * coseno + (velocidad + freno * w * falta) * seno);
    this.velocidad = queda * (velocidad * coseno - (freno * velocidad + w * falta) * w * seno);
    return this.valor;
  }

  poner(valor: number) {
    this.valor = valor;
    this.velocidad = 0;
  }
}
