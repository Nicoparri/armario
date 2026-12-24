import { Hilo } from './hilo';

const puntosDe = (hilo: Hilo) => {
  const numeros = hilo.trazo.match(/-?[\d.]+/g)!.map(Number);
  return Array.from({ length: numeros.length / 2 }, (_, i) => ({
    x: numeros[2 * i],
    y: numeros[2 * i + 1],
  }));
};
const [A, B] = [
  { x: 0, y: 100 },
  { x: 120, y: 140 },
];

it('va de una punta a la otra y cuelga entre ellas', () => {
  const hilo = new Hilo(A, B);
  for (let i = 0; i < 300; i++) hilo.avanzar(1 / 60, A, B);
  const puntos = puntosDe(hilo);
  expect(puntos[0]).toEqual(A);
  expect(puntos.at(-1)).toEqual(B);
  const enMedio = puntos[Math.floor(puntos.length / 2)];
  expect(enMedio.y).toBeGreaterThan(125);
  expect(enMedio.y).toBeLessThan(170);
});

it('sigue a las puntas cuando se mueven, con retraso, y acaba quieto', () => {
  const hilo = new Hilo(A, B);
  const lejos = { x: 160, y: 40 };
  hilo.avanzar(1 / 60, A, lejos);
  expect(puntosDe(hilo).at(-1)).toEqual(lejos);
  for (let i = 0; i < 600; i++) hilo.avanzar(1 / 60, A, lejos);
  const antes = hilo.trazo;
  hilo.avanzar(1 / 60, A, lejos);
  expect(puntosDe(hilo)[4].x).toBeCloseTo(Number(antes.match(/-?[\d.]+/g)![8]), 0);
});

it('un parón largo no lo descontrola', () => {
  const hilo = new Hilo(A, B);
  hilo.avanzar(30, A, { x: -500, y: 900 });
  for (const { x, y } of puntosDe(hilo)) {
    expect(Math.abs(x)).toBeLessThan(700);
    expect(Math.abs(y)).toBeLessThan(1300);
  }
});
