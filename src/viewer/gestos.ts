import type { Mirador } from './mirador';

type Punto = { x: number; y: number };

const TOQUE = { recorrido: 10, espera: 300, duracion: 500 };
/** Píxeles que gira cada pulsación de una flecha. */
const PASO_TECLA = 48;
/** Milisegundos finales del gesto que cuentan para saber a qué velocidad se ha soltado. */
const IMPULSO = 90;

const medio = (a: Punto, b: Punto): Punto => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
const separacion = (a: Punto, b: Punto) => Math.max(1, Math.hypot(a.x - b.x, a.y - b.y));

type Respuestas = {
  /** Hay algo nuevo que pintar. */
  alCambiar: () => void;
  /** Un toque suelto, en píxeles del lienzo. `seguido`: el segundo de dos. */
  alTocar: (punto: Punto, seguido: boolean) => void;
};

/**
 * Un dedo o el ratón gira, y al soltarlo en marcha sigue girando; dos dedos acercan, suben y bajan; la
 * rueda acerca. Devuelve cómo dejar de escuchar.
 */
export function escucharGestos(
  zona: HTMLElement,
  mirador: Mirador,
  { alCambiar, alTocar }: Respuestas,
) {
  const dedos = new Map<number, Punto>();
  let recorrido = 0;
  let empieza = 0;
  /** Ha habido dos dedos. Nunca se levantan a la vez: el que queda no gira ni toca nada. */
  let conDos = false;
  let ultimoToque = { momento: 0, x: 0, y: 0 };
  /** Lo último que se ha movido el dedo. */
  let rastro: { momento: number; x: number }[] = [];

  const enElLienzo = ({ clientX, clientY }: MouseEvent): Punto => {
    const { left, top } = zona.getBoundingClientRect();
    return { x: clientX - left, y: clientY - top };
  };

  const bajar = (evento: PointerEvent) => {
    if (evento.button !== 0) return;
    zona.setPointerCapture(evento.pointerId);
    if (dedos.size === 0) {
      recorrido = 0;
      empieza = evento.timeStamp;
    }
    conDos = dedos.size > 0;
    rastro = [];
    dedos.set(evento.pointerId, enElLienzo(evento));
    mirador.soltar(0);
  };

  const mover = (evento: PointerEvent) => {
    const antes = dedos.get(evento.pointerId);
    if (!antes) return;
    const ahora = enElLienzo(evento);
    const otro = [...dedos].find(([id]) => id !== evento.pointerId)?.[1];
    recorrido += Math.hypot(ahora.x - antes.x, ahora.y - antes.y);
    dedos.set(evento.pointerId, ahora);

    if (otro) {
      const [desde, hasta] = [medio(antes, otro), medio(ahora, otro)];
      mirador.acercar(separacion(ahora, otro) / separacion(antes, otro), hasta.y);
      mirador.desplazar(hasta.y - desde.y);
      mirador.girar(hasta.x - desde.x, 0);
    } else if (!conDos) {
      mirador.girar(ahora.x - antes.x, ahora.y - antes.y);
      rastro.push({ momento: evento.timeStamp, x: ahora.x });
    }
    alCambiar();
  };

  const levantar = (evento: PointerEvent) => {
    if (!dedos.delete(evento.pointerId) || dedos.size > 0) return;
    if (evento.type !== 'pointerup' || conDos) return;
    const { timeStamp: momento } = evento;
    if (recorrido > TOQUE.recorrido) {
      const [primero] = (rastro = rastro.filter((paso) => momento - paso.momento < IMPULSO));
      const ultimo = rastro.at(-1);
      if (!ultimo || ultimo === primero) return;
      mirador.soltar(((ultimo.x - primero.x) / (momento - primero.momento)) * 1000);
      alCambiar();
      return;
    }
    if (momento - empieza > TOQUE.duracion) return;
    const punto = enElLienzo(evento);
    const seguido =
      momento - ultimoToque.momento < TOQUE.espera && separacion(ultimoToque, punto) < 40;
    ultimoToque = { momento: seguido ? 0 : momento, ...punto };
    alTocar(punto, seguido);
    alCambiar();
  };

  const rodar = (evento: WheelEvent) => {
    evento.preventDefault();
    const lineas = evento.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : 1;
    // El gesto de pellizcar del panel táctil llega como rueda con Ctrl y pasos pequeños.
    const paso = evento.deltaY * lineas * (evento.ctrlKey ? 0.01 : 0.0015);
    mirador.acercar(Math.exp(-paso), enElLienzo(evento).y);
    alCambiar();
  };

  const TECLAS: Record<string, () => void> = {
    ArrowLeft: () => mirador.girar(-PASO_TECLA, 0),
    ArrowRight: () => mirador.girar(PASO_TECLA, 0),
    ArrowUp: () => mirador.girar(0, -PASO_TECLA),
    ArrowDown: () => mirador.girar(0, PASO_TECLA),
    '+': () => mirador.acercar(1.2),
    '-': () => mirador.acercar(1 / 1.2),
    '0': () => mirador.volver(),
  };
  const pulsar = (evento: KeyboardEvent) => {
    const accion = TECLAS[evento.key];
    if (!accion || evento.ctrlKey || evento.metaKey || evento.altKey) return;
    evento.preventDefault();
    accion();
    alCambiar();
  };

  // Safari ampliaría la página entera al pellizcar.
  const impedir = (evento: Event) => evento.preventDefault();

  const escuchas = new AbortController();
  const { signal } = escuchas;
  zona.addEventListener('pointerdown', bajar, { signal });
  zona.addEventListener('pointermove', mover, { signal });
  zona.addEventListener('pointerup', levantar, { signal });
  zona.addEventListener('pointercancel', levantar, { signal });
  zona.addEventListener('wheel', rodar, { signal, passive: false });
  zona.addEventListener('keydown', pulsar, { signal });
  zona.addEventListener('gesturestart', impedir, { signal });
  return () => escuchas.abort();
}
