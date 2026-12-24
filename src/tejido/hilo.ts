export type Punto = { x: number; y: number };
type Nudo = Punto & { antesX: number; antesY: number };

const NUDOS = 9;
/** Cuánto más largo es que la distancia que cubre, y píxeles de sobra: así cuelga un poco. */
const HOLGURA = { parte: 1.05, fija: 7 };
/** Píxeles por segundo al cuadrado: menos que la de verdad, para que se vea caer. */
const GRAVEDAD = 1500;
const ROCE = 3.4;
const VUELTAS = 6;
const PASO = 1 / 90;

const mezclar = (a: Punto, b: Punto, parte: number): Punto => ({
  x: a.x + (b.x - a.x) * parte,
  y: a.y + (b.y - a.y) * parte,
});

/** Un hilo sujeto por sus dos puntas, que cuelga entre ellas y las sigue. */
export class Hilo {
  private readonly nudos: Nudo[];

  constructor(desde: Punto, hasta: Punto) {
    this.nudos = Array.from({ length: NUDOS }, () => ({ x: 0, y: 0, antesX: 0, antesY: 0 }));
    this.tender(desde, hasta);
  }

  /** Lo deja colgando y quieto entre dos puntos. */
  tender(desde: Punto, hasta: Punto) {
    const lejos = Math.hypot(hasta.x - desde.x, hasta.y - desde.y);
    this.nudos.forEach((nudo, i) => {
      const parte = i / (NUDOS - 1);
      const { x, y } = mezclar(desde, hasta, parte);
      nudo.x = nudo.antesX = x;
      nudo.y = nudo.antesY = y + 4 * parte * (1 - parte) * (0.13 * lejos + HOLGURA.fija);
    });
  }

  avanzar(segundos: number, desde: Punto, hasta: Punto) {
    for (let falta = Math.min(segundos, 0.1); falta > 1e-6; falta -= PASO) {
      this.dar(Math.min(falta, PASO), desde, hasta);
    }
  }

  private dar(paso: number, desde: Punto, hasta: Punto) {
    const { nudos } = this;
    const queda = Math.exp(-ROCE * paso);
    for (const nudo of nudos) {
      const { x, y } = nudo;
      nudo.x += (x - nudo.antesX) * queda;
      nudo.y += (y - nudo.antesY) * queda + GRAVEDAD * paso * paso;
      nudo.antesX = x;
      nudo.antesY = y;
    }
    const largo =
      Math.hypot(hasta.x - desde.x, hasta.y - desde.y) * HOLGURA.parte + HOLGURA.fija;
    const tramo = largo / (NUDOS - 1);
    for (let vuelta = 0; vuelta < VUELTAS; vuelta++) {
      Object.assign(nudos[0], desde);
      Object.assign(nudos[NUDOS - 1], hasta);
      for (let i = 1; i < NUDOS; i++) acercar(nudos[i - 1], nudos[i], tramo);
    }
    Object.assign(nudos[0], desde);
    Object.assign(nudos[NUDOS - 1], hasta);
  }

  /** Para el atributo `d` de un `<path>`. */
  get trazo(): string {
    const { nudos } = this;
    const poner = ({ x, y }: Punto) => `${x.toFixed(1)} ${y.toFixed(1)}`;
    const curvas = nudos
      .slice(1, -1)
      .map((nudo, i) => {
        const fin = i === nudos.length - 3 ? nudos[i + 2] : mezclar(nudo, nudos[i + 2], 0.5);
        return `Q${poner(nudo)} ${poner(fin)}`;
      });
    return `M${poner(nudos[0])}${curvas.join('')}`;
  }
}

/** Un hilo no se estira, pero sí se dobla: solo se corrige si están demasiado lejos. */
function acercar(a: Nudo, b: Nudo, largo: number) {
  const [dx, dy] = [b.x - a.x, b.y - a.y];
  const lejos = Math.hypot(dx, dy);
  if (lejos <= largo) return;
  const parte = (lejos - largo) / lejos / 2;
  a.x += dx * parte;
  a.y += dy * parte;
  b.x -= dx * parte;
  b.y -= dy * parte;
}
