import { Balanceo } from './balanceo';

const CUADRO = 1 / 60;

function dejar(balanceo: Balanceo, segundos: number, tiron = 0) {
  const grados: number[] = [];
  let sigue = true;
  for (let t = 0; t < segundos; t += CUADRO) {
    sigue = balanceo.avanzar(CUADRO, tiron);
    grados.push(balanceo.grados);
  }
  return { grados, sigue };
}

it('sin tocarla, no se mueve', () => {
  expect(dejar(new Balanceo(0.5), 1)).toEqual({ grados: Array(60).fill(0), sigue: false });
});

it('con un golpe va a un lado y al otro, cada vez menos, y se para', () => {
  const balanceo = new Balanceo(0.5);
  balanceo.empujar(1.2);
  const { grados, sigue } = dejar(balanceo, 1.2);
  const [ida, vuelta] = [Math.max(...grados), -Math.min(...grados)];
  expect(ida).toBeGreaterThan(5);
  expect(vuelta).toBeGreaterThan(ida * 0.4);
  expect(vuelta).toBeLessThan(ida);
  expect(sigue).toBe(true);
  expect(dejar(balanceo, 8).sigue).toBe(false);
  expect(balanceo.grados).toBe(0);
});

it('si la barra se va hacia un lado, cuelga hacia el otro, sin dar la vuelta', () => {
  const balanceo = new Balanceo(0);
  const { grados } = dejar(balanceo, 2, 60);
  expect(Math.max(...grados)).toBeLessThan(20);
  expect(Math.min(...grados)).toBeGreaterThanOrEqual(0);
});

it('da igual a cuántos fotogramas por segundo vaya la pantalla', () => {
  const [rapida, lenta] = [new Balanceo(0.3), new Balanceo(0.3)];
  rapida.empujar(1);
  lenta.empujar(1);
  for (let i = 0; i < 60; i++) rapida.avanzar(1 / 120, 0);
  for (let i = 0; i < 15; i++) lenta.avanzar(1 / 30, 0);
  expect(lenta.grados).toBeCloseTo(rapida.grados, 1);
});
