import { escucharGestos } from './gestos';
import { Mirador } from './mirador';

const zona = document.createElement('div');
zona.setPointerCapture = () => {};
const alTocar = jest.fn();
const alCambiar = jest.fn();
let mirador: Mirador;
let dejar: () => void;

beforeEach(() => {
  alTocar.mockReset();
  alCambiar.mockReset();
  mirador = new Mirador();
  mirador.medir({ ancho: 400, alto: 800 });
  dejar = escucharGestos(zona, mirador, { alTocar, alCambiar });
});
afterEach(() => dejar());

function apuntar(tipo: string, x: number, y: number, momento: number, pointerId = 1) {
  // jsdom no tiene PointerEvent.
  const evento = new MouseEvent(tipo, { button: 0, clientX: x, clientY: y });
  Object.defineProperties(evento, { pointerId: { value: pointerId }, timeStamp: { value: momento } });
  zona.dispatchEvent(evento);
}
function tocar(x: number, y: number, momento: number) {
  apuntar('pointerdown', x, y, momento);
  apuntar('pointerup', x, y, momento + 40);
}

it('distingue el segundo de dos toques seguidos en el mismo sitio, pero no el tercero', () => {
  tocar(200, 300, 1000);
  tocar(204, 298, 1200);
  tocar(204, 298, 1400);
  expect(alTocar.mock.calls.map(([, seguido]) => seguido)).toEqual([false, true, false]);
  // Lejos, o tarde, son dos toques sueltos.
  tocar(40, 700, 1600);
  tocar(40, 700, 2600);
  expect(alTocar.mock.calls.slice(3).map(([, seguido]) => seguido)).toEqual([false, false]);
});

it('arrastrar o dejar el dedo apoyado no es tocar', () => {
  apuntar('pointerdown', 200, 300, 1000);
  apuntar('pointermove', 260, 300, 1050);
  apuntar('pointerup', 260, 300, 1100);
  apuntar('pointerdown', 200, 300, 2000);
  apuntar('pointerup', 200, 300, 2800);
  expect(alTocar).not.toHaveBeenCalled();
});

it('al juntar dos dedos se aleja hasta verlo entero', () => {
  mirador.mirar('torso');
  expect(mirador.entero).toBe(false);
  apuntar('pointerdown', 200, 200, 1000, 1);
  apuntar('pointerdown', 200, 600, 1000, 2);
  apuntar('pointermove', 200, 380, 1100, 1);
  expect(mirador.entero).toBe(true);
  expect(alCambiar).toHaveBeenCalled();
  apuntar('pointerup', 200, 380, 1150, 1);
  apuntar('pointerup', 200, 600, 1190, 2);
});

it('después de pellizcar, el dedo que se levanta el último ni gira ni toca nada', () => {
  const girar = jest.spyOn(mirador, 'girar');
  const soltar = jest.spyOn(mirador, 'soltar');
  apuntar('pointerdown', 200, 300, 1000, 1);
  apuntar('pointerdown', 200, 500, 1010, 2);
  apuntar('pointermove', 200, 260, 1100, 1);
  apuntar('pointerup', 200, 260, 1120, 1);
  girar.mockClear();
  soltar.mockClear();
  for (const paso of [1, 2, 3]) apuntar('pointermove', 200 + paso * 8, 500, 1120 + paso * 12, 2);
  apuntar('pointerup', 224, 500, 1160, 2);
  expect([girar, soltar, alTocar].flatMap(({ mock }) => mock.calls)).toEqual([]);
  // El gesto siguiente, con un dedo, vuelve a girar.
  apuntar('pointerdown', 200, 300, 2000);
  apuntar('pointermove', 260, 300, 2050);
  expect(girar).toHaveBeenCalledTimes(1);
  apuntar('pointerup', 260, 300, 2060);
});
