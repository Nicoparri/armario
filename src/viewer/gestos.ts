import type { Mirador } from './mirador';

type Punto = { x: number; y: number };

const TOQUE = { recorrido: 10, espera: 300 };
const PASO_TECLA = 0.06;

const medio = (a: Punto, b: Punto): Punto => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
const separacion = (a: Punto, b: Punto) => Math.max(1, Math.hypot(a.x - b.x, a.y - b.y));

/**
 * Un dedo o el ratón gira; dos dedos acercan, suben y bajan; la rueda acerca; dos toques acercan a
 * lo señalado. Devuelve cómo dejar de escuchar.
 */
export function escucharGestos(zona: HTMLElement, mirador: Mirador, alCambiar: () => void) {
  const dedos = new Map<number, Punto>();
  let recorrido = 0;
  let ultimoToque = { momento: 0, x: 0, y: 0 };

  const caja = () => zona.getBoundingClientRect();
  /** Altura señalada: -1 abajo, 1 arriba. */
  const puntero = (y: number) => {
    const { top, height } = caja();
    return 1 - (2 * (y - top)) / height;
  };

  const bajar = (evento: PointerEvent) => {
    if (evento.button !== 0) return;
    zona.setPointerCapture(evento.pointerId);
    if (dedos.size === 0) recorrido = 0;
    dedos.set(evento.pointerId, { x: evento.clientX, y: evento.clientY });
  };

  const mover = (evento: PointerEvent) => {
    const antes = dedos.get(evento.pointerId);
    if (!antes) return;
    const ahora = { x: evento.clientX, y: evento.clientY };
    const alto = caja().height;
    const otro = [...dedos].find(([id]) => id !== evento.pointerId)?.[1];
    recorrido += Math.hypot(ahora.x - antes.x, ahora.y - antes.y);
    dedos.set(evento.pointerId, ahora);

    if (otro) {
      const [desde, hasta] = [medio(antes, otro), medio(ahora, otro)];
      mirador.acercar(separacion(ahora, otro) / separacion(antes, otro), puntero(hasta.y));
      mirador.desplazar((hasta.y - desde.y) / alto);
      mirador.girar((hasta.x - desde.x) / alto, 0);
    } else {
      mirador.girar((ahora.x - antes.x) / alto, (ahora.y - antes.y) / alto);
    }
    alCambiar();
  };

  const levantar = (evento: PointerEvent) => {
    if (!dedos.delete(evento.pointerId) || dedos.size > 0) return;
    if (evento.type !== 'pointerup' || recorrido > TOQUE.recorrido) return;
    const { clientX: x, clientY: y, timeStamp: momento } = evento;
    const seguido =
      momento - ultimoToque.momento < TOQUE.espera && separacion(ultimoToque, { x, y }) < 40;
    ultimoToque = { momento: seguido ? 0 : momento, x, y };
    if (!seguido) return;
    mirador.alternarZoom(puntero(y));
    alCambiar();
  };

  const rodar = (evento: WheelEvent) => {
    evento.preventDefault();
    const lineas = evento.deltaMode === WheelEvent.DOM_DELTA_LINE ? 16 : 1;
    // El gesto de pellizcar del panel táctil llega como rueda con Ctrl y pasos pequeños.
    const paso = evento.deltaY * lineas * (evento.ctrlKey ? 0.01 : 0.0015);
    mirador.acercar(Math.exp(-paso), puntero(evento.clientY));
    alCambiar();
  };

  const TECLAS: Record<string, () => void> = {
    ArrowLeft: () => mirador.girar(-PASO_TECLA, 0),
    ArrowRight: () => mirador.girar(PASO_TECLA, 0),
    ArrowUp: () => mirador.girar(0, -PASO_TECLA),
    ArrowDown: () => mirador.girar(0, PASO_TECLA),
    '+': () => mirador.acercar(1.2, 0.5),
    '-': () => mirador.acercar(1 / 1.2, 0.5),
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
