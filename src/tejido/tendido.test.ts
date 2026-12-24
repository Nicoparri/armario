import { repartir, Tendido, type Atada, type Zona } from './tendido';

const ZONA: Zona = {
  ancho: 90,
  alto: 44,
  izquierda: { borde: 100, arriba: 160, abajo: 560 },
  derecha: { borde: 290, arriba: 280, abajo: 560 },
};
const atadas: Atada[] = [
  { id: 'sudadera', lado: 'izquierda', costura: { x: 150, y: 240 } },
  { id: 'zapatillas', lado: 'izquierda', costura: { x: 170, y: 540 } },
  { id: 'pantalon', lado: 'derecha', costura: { x: 230, y: 400 } },
];

it('separa las que se pisarían sin sacar ninguna de su sitio', () => {
  const hueco = { borde: 0, arriba: 100, abajo: 400 };
  expect(repartir([150, 260], 44, hueco)).toEqual([150, 260]);
  expect(repartir([260, 150], 44, hueco)).toEqual([260, 150]);
  const juntas = repartir([200, 205, 198], 44, hueco).sort((a, b) => a - b);
  expect(juntas[1] - juntas[0]).toBeGreaterThanOrEqual(44);
  expect(juntas[2] - juntas[1]).toBeGreaterThanOrEqual(44);
  expect(repartir([20, 390], 44, hueco)).toEqual([100, 356]);
  expect(repartir([380, 390], 44, hueco)).toEqual([304, 356]);
});

it('cada una sale de su prenda y acaba a su altura, en su lado', () => {
  const tendido = new Tendido();
  const [primera] = tendido.avanzar(atadas, ZONA, 0, false);
  expect(primera.x + ZONA.ancho).toBe(150);
  let tendidas = tendido.avanzar(atadas, ZONA, 1 / 60, false);
  for (let i = 0; i < 120; i++) tendidas = tendido.avanzar(atadas, ZONA, 1 / 60, false);
  const [sudadera, zapatillas, pantalon] = tendidas;
  expect(sudadera.x).toBeCloseTo(10, 1);
  expect(sudadera.y).toBeCloseTo(218, 1);
  expect(zapatillas.y).toBeCloseTo(516, 1);
  expect(pantalon.x).toBeCloseTo(290, 1);
  expect(pantalon.costura).toEqual({ x: expect.closeTo(230, 1), y: expect.closeTo(400, 1) });
});

it('sin animaciones va directa a su sitio, y al quitarse la prenda desaparece', () => {
  const tendido = new Tendido();
  expect(tendido.avanzar(atadas, ZONA, 0, true)[0]).toMatchObject({ x: 10, y: 218 });
  expect(tendido.avanzar(atadas.slice(1), ZONA, 0, true).map(({ id }) => id)).toEqual([
    'zapatillas',
    'pantalon',
  ]);
});
