/** @jest-environment node */
import { Animador } from './animador';
import { azar, Muelle, recorrer, suave, vaiven } from './curvas';
import { LADOS } from './huesos';
import { MANDOS, type Mandos } from './mandos';
import { POSES, type Pose } from './posturas';

const DE_FRENTE = { gira: 0, inclina: 0 };
const PASO = 1 / 60;

/** Todo lo que hace en unos segundos, fotograma a fotograma. */
function grabar(
  semilla: number,
  segundos: number,
  camara = DE_FRENTE,
  animador = new Animador(semilla),
  paso = PASO,
) {
  const tomas: Mandos[] = [];
  for (let t = 0; t < segundos; t += paso) tomas.push({ ...animador.avanzar(paso, camara) });
  return tomas;
}

const rango = (tomas: Mandos[], mando: keyof Mandos) => {
  const valores = tomas.map((toma) => toma[mando]);
  return Math.max(...valores) - Math.min(...valores);
};

describe('Animador', () => {
  it('se puede repetir: la misma semilla da los mismos movimientos', () => {
    expect(grabar(4, 20)).toEqual(grabar(4, 20));
    expect(grabar(4, 2)).not.toEqual(grabar(5, 2));
  });

  it('nunca da un tirón', () => {
    for (const semilla of [1, 2, 3]) {
      const tomas = grabar(semilla, 90);
      for (const mando of MANDOS) {
        // Los ojos y los párpados sí se mueven de golpe.
        if (/^(ojos|parpado)/.test(mando)) continue;
        const salto = Math.max(
          ...tomas.slice(1).map((toma, i) => Math.abs(toma[mando] - tomas[i][mando])),
        );
        expect([mando, salto < 3]).toEqual([mando, true]);
      }
    }
  });

  it('respira, cambia el peso de pierna y parpadea', () => {
    const tomas = grabar(7, 60);
    expect(rango(tomas, 'aire')).toBeGreaterThan(0.9);
    expect(rango(tomas, 'cadera_x')).toBeGreaterThan(5);
    expect(rango(tomas, 'parpado')).toBeCloseTo(1, 1);
    const cerrados = tomas.filter(({ parpado }) => parpado > 0.5).length / tomas.length;
    expect(cerrados).toBeLessThan(0.08);
  });

  it('los ojos no se salen de su sitio, aunque haya pocos fotogramas', () => {
    for (const ritmo of [60, 30, 20, 15]) {
      const tomas = grabar(6, 40, { gira: 50, inclina: 20 }, new Animador(6), 1 / ritmo);
      const mayor = (mando: keyof Mandos) => Math.max(...tomas.map((toma) => Math.abs(toma[mando])));
      expect([ritmo, mayor('ojos_gira') <= 24.01, mayor('ojos_inclina') <= 14.01]).toEqual([
        ritmo,
        true,
        true,
      ]);
    }
  });

  it('un pie que cambia de sitio se levanta: no resbala', () => {
    for (const semilla of [1, 2, 3, 4]) {
      const tomas = grabar(semilla, 90);
      tomas.slice(1).forEach((toma, i) => {
        for (const lado of LADOS) {
          const cambia = (mando: 'pie_x' | 'pie_z') =>
            toma[`${mando}_${lado}`] - tomas[i][`${mando}_${lado}`];
          if (Math.hypot(cambia('pie_x'), cambia('pie_z')) < 0.01) continue;
          expect(toma[`pie_sube_${lado}`] + toma[`talon_${lado}`]).toBeGreaterThan(0.05);
        }
      });
    }
  });

  it('sigue a la cámara con la cabeza sin forzar el cuello, y se olvida de ella si va detrás', () => {
    const media = (tomas: Mandos[]) =>
      tomas.slice(-120).reduce((suma, toma) => suma + toma.cabeza_gira, 0) / 120;
    expect(media(grabar(3, 6, { gira: 45, inclina: 0 }))).toBeGreaterThan(18);
    expect(media(grabar(3, 6, { gira: -45, inclina: 0 }))).toBeLessThan(-18);
    expect(Math.abs(media(grabar(3, 6, { gira: 170, inclina: 0 })))).toBeLessThan(4);
    const tope = Math.max(...grabar(3, 40, { gira: 80, inclina: 0 }).map((t) => Math.abs(t.cabeza_gira)));
    expect(tope).toBeLessThan(75);
  });

  it('hace lo que se le pide', () => {
    const animador = new Animador(1);
    animador.pedir('saludar');
    const codo = Math.max(...grabar(1, 2, DE_FRENTE, animador).map((toma) => toma.codo_der));
    expect(codo).toBeGreaterThan(90);
  });

  it('adopta una pose sin tirones, aunque estuviera saludando, y se queda en ella', () => {
    for (const pose of Object.keys(POSES) as Pose[]) {
      const animador = new Animador(2);
      animador.pedir('saludar');
      const antes = grabar(2, 1, DE_FRENTE, animador);
      animador.adoptar(pose);
      const tomas = [antes.at(-1)!, ...grabar(2, 25, DE_FRENTE, animador)];
      for (const mando of ['codo_der', 'separa_der', 'cadera_x', 'tronco_gira'] as const) {
        const salto = tomas.slice(1).map((toma, i) => Math.abs(toma[mando] - tomas[i][mando]));
        expect([pose, mando, Math.max(...salto) < 6]).toEqual([pose, mando, true]);
      }
      const posando = tomas.slice(120);
      expect(rango(posando, 'pie_z_der')).toBeCloseTo(0);
      expect(rango(posando, 'codo_der')).toBeLessThan(8);
      expect(rango(posando, 'aire')).toBeGreaterThan(0.9);
    }
  });

  it('al dejar la pose vuelve a cambiar el peso de pierna', () => {
    const animador = new Animador(2);
    animador.adoptar('firme');
    grabar(2, 3, DE_FRENTE, animador);
    animador.adoptar(null);
    expect(rango(grabar(2, 90, DE_FRENTE, animador), 'cadera_x')).toBeGreaterThan(5);
  });

  it('sin movimiento da la pose exacta', () => {
    const animador = new Animador(3);
    expect(animador.detener()).toMatchObject(POSES.natural);
    animador.adoptar('paso');
    expect(animador.detener()).toMatchObject(POSES.paso);
    expect(animador.detener().parpado).toBe(0);
  });

  it('se mueve igual con la mitad de fotogramas', () => {
    const [a, b] = [60, 30].map((ritmo) => grabar(9, 1, DE_FRENTE, new Animador(9), 1 / ritmo).at(-1)!);
    for (const mando of MANDOS) expect([mando, Math.abs(a[mando] - b[mando]) < 0.5]).toEqual([mando, true]);
  });
});

describe('curvas', () => {
  it('recorrer pasa por sus claves, no se sale de ellas y se queda quieta fuera', () => {
    const claves = [[0, 0], [1, 10], [2, 10], [3, -4]] as const;
    for (const [momento, valor] of claves) expect(recorrer(claves, momento)).toBeCloseTo(valor);
    for (let t = -1; t < 4; t += 0.05) {
      expect(recorrer(claves, t)).toBeLessThanOrEqual(10 + 1e-9);
      expect(recorrer(claves, t)).toBeGreaterThanOrEqual(-4 - 1e-9);
    }
    expect(recorrer(claves, 1.5)).toBeCloseTo(10);
    expect(recorrer(claves, 9)).toBe(-4);
  });

  it('suave y vaivén se quedan en sus límites', () => {
    expect([suave(-1), suave(0), suave(0.5), suave(1), suave(3)]).toEqual([0, 0, 0.5, 1, 1]);
    for (let t = 0; t < 60; t += 0.1) expect(Math.abs(vaiven(t, 5, 2))).toBeLessThanOrEqual(1);
  });

  it('un muelle hace lo mismo a cualquier ritmo de fotogramas', () => {
    for (const [frecuencia, freno] of [
      [5, 1],
      [0.95, 0.32],
      [2, 0.9],
    ]) {
      const a = [60, 30, 15].map((ritmo) => {
        const muelle = new Muelle(frecuencia, freno);
        for (let i = 0; i < ritmo * 0.4; i++) muelle.seguir(10, 1 / ritmo);
        return muelle.valor;
      });
      expect(a[1]).toBeCloseTo(a[0], 6);
      expect(a[2]).toBeCloseTo(a[0], 6);
    }
  });

  it('un muelle llega a su meta, y con poco freno se pasa antes', () => {
    const [suelto, frenado] = [new Muelle(1, 0.3), new Muelle(1, 1)];
    const recorrido = [suelto, frenado].map((muelle) =>
      Array.from({ length: 600 }, () => muelle.seguir(1, PASO)),
    );
    expect(Math.max(...recorrido[0])).toBeGreaterThan(1.1);
    expect(Math.max(...recorrido[1])).toBeLessThan(1.001);
    for (const valores of recorrido) expect(valores.at(-1)).toBeCloseTo(1, 3);
  });

  it('el azar se repite y se reparte entre 0 y 1', () => {
    const [a, b] = [azar(5), azar(5)];
    const valores = Array.from({ length: 500 }, a);
    expect(valores).toEqual(Array.from({ length: 500 }, b));
    expect(Math.min(...valores)).toBeGreaterThanOrEqual(0);
    expect(Math.max(...valores)).toBeLessThan(1);
    expect(valores.reduce((x, y) => x + y) / 500).toBeCloseTo(0.5, 1);
  });
});
