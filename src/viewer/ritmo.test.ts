/** @jest-environment node */
let Ritmo: typeof import('./ritmo').Ritmo;

beforeEach(() => {
  // Lo que se aprende del dispositivo dura toda la sesión: cada prueba empieza de cero.
  jest.isolateModules(() => {
    ({ Ritmo } = jest.requireActual<typeof import('./ritmo')>('./ritmo'));
  });
});

/** Avisa cada `cada` milisegundos y devuelve los avances de los fotogramas que se han pintado. */
function correr(ritmo: InstanceType<typeof Ritmo>, segundos: number, cada: number, prisa: boolean) {
  const avances: number[] = [];
  for (let t = 0; t < segundos * 1000; t += cada) {
    const avance = ritmo.marcar(t, prisa);
    if (avance) avances.push(avance);
  }
  return avances;
}

it('en un móvil pinta la mitad de los fotogramas en reposo y todos con prisa', () => {
  expect(correr(new Ritmo(true, 3), 2, 1000 / 60, false).length).toBeCloseTo(60, -1);
  expect(correr(new Ritmo(true, 3), 2, 1000 / 60, true).length).toBeCloseTo(120, -1);
  expect(correr(new Ritmo(false, 1), 2, 1000 / 60, false).length).toBeCloseTo(120, -1);
});

it('en una pantalla rápida no pinta de más', () => {
  expect(correr(new Ritmo(false, 1), 1, 1000 / 144, true).length).toBeLessThan(75);
});

it('el tiempo que avanza es el que ha pasado, menos después de una pausa', () => {
  const ritmo = new Ritmo(false, 2);
  const avances = correr(ritmo, 2, 20, true);
  expect(avances.slice(1).reduce((a, b) => a + b)).toBeCloseTo(1.98, 1);
  expect(ritmo.marcar(60_000, true)).toBeLessThan(0.07);
});

it('baja la resolución si el dispositivo no puede, y no la vuelve a subir', () => {
  const ritmo = new Ritmo(true, 3);
  expect(ritmo.resolucion).toBe(2);
  correr(ritmo, 1, 60, true);
  expect(ritmo.resolucion).toBe(2);
  correr(ritmo, 30, 60, true);
  expect(ritmo.resolucion).toBe(1);
  expect(new Ritmo(true, 3).resolucion).toBe(1);
});

it('un tirón suelto o una pausa no bajan la resolución', () => {
  const ritmo = new Ritmo(false, 1.5);
  for (let t = 0; t < 60_000; t += 1000 / 60) ritmo.marcar(t % 2000 < 17 ? t + 200 : t, true);
  expect(ritmo.resolucion).toBe(1.5);
});

it('descansa cuando nadie toca nada', () => {
  const ritmo = new Ritmo(true, 2);
  ritmo.tocar(1000);
  expect(ritmo.descansa(60_000)).toBe(false);
  expect(ritmo.descansa(200_000)).toBe(true);
  ritmo.tocar(200_000);
  expect(ritmo.descansa(200_001)).toBe(false);
});
