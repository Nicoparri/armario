/** @jest-environment node */
import { Quaternion, Vector3 } from 'three';

import { crearModelo } from '../maniqui-de-prueba';
import { ADEMANES } from './ademanes';
import { recorrer, type Clave } from './curvas';
import { Esqueleto } from './esqueleto';
import { LADOS, type Hueso } from './huesos';
import { enCero, espejo, type Mando, type Postura } from './mandos';
import { EN_LA_IZQUIERDA } from './posturas';

function crear() {
  const modelo = crearModelo();
  const esqueleto = new Esqueleto(modelo);
  const posar = (postura: Postura) => {
    esqueleto.posar({ ...enCero(), ...postura });
    modelo.updateMatrixWorld(true);
  };
  const donde = (hueso: Hueso) => esqueleto.huesos[hueso].getWorldPosition(new Vector3());
  const giro = (hueso: Hueso) => esqueleto.huesos[hueso].getWorldQuaternion(new Quaternion());
  return { esqueleto, posar, donde, giro };
}

const POSTURAS: Record<string, Postura> = {
  quieto: {},
  'peso a la izquierda': EN_LA_IZQUIERDA,
  'peso a la derecha': espejo(EN_LA_IZQUIERDA),
  'cadera muy movida': { cadera_x: 7, cadera_z: -4, cadera_gira: 12, cadera_ladea: 8, cadera_inclina: 6 },
  agachado: { cadera_y: -12, tronco_inclina: 15 },
};

describe('Esqueleto', () => {
  it.each(Object.entries(POSTURAS))('los pies no se mueven del sitio: %s', (_, postura) => {
    const { posar, donde, giro } = crear();
    posar({});
    const pisadas = LADOS.map((lado) => [donde(`pie_${lado}`), donde(`punta_${lado}`)]).flat();
    const plantas = LADOS.map((lado) => giro(`pie_${lado}`));
    posar(postura);
    const ahora = LADOS.map((lado) => [donde(`pie_${lado}`), donde(`punta_${lado}`)]).flat();
    ahora.forEach((sitio, i) => expect(sitio.distanceTo(pisadas[i])).toBeLessThan(1e-4));
    LADOS.forEach((lado, i) => expect(giro(`pie_${lado}`).angleTo(plantas[i])).toBeLessThan(1e-3));
  });

  it('las piernas nunca se estiran más de lo que miden, y la rodilla se dobla hacia delante', () => {
    const { esqueleto, posar, donde } = crear();
    for (const postura of Object.values(POSTURAS)) {
      posar(postura);
      for (const lado of LADOS) {
        const [cadera, rodilla, pie] = (['muslo', 'pierna', 'pie'] as const).map((h) =>
          donde(`${h}_${lado}`),
        );
        const { lugares } = esqueleto;
        const muslo = lugares[`muslo_${lado}`].distanceTo(lugares[`pierna_${lado}`]);
        expect(cadera.distanceTo(rodilla)).toBeCloseTo(muslo, 5);
        const recta = cadera.clone().lerp(pie, 0.5);
        expect(rodilla.z).toBeGreaterThan(recta.z);
      }
    }
  });

  it('al levantar el talón gira sobre la punta y los dedos siguen planos', () => {
    const { posar, donde, giro } = crear();
    posar({});
    const [punta, talon] = [donde('punta_izq'), donde('pie_izq')];
    posar({ talon_izq: 20 });
    expect(donde('punta_izq').distanceTo(punta)).toBeLessThan(1e-4);
    expect(donde('pie_izq').y).toBeGreaterThan(talon.y + 0.03);
    const arriba = new Vector3(0, 1, 0).applyQuaternion(giro('punta_izq'));
    expect(arriba.y).toBeCloseTo(1, 5);
  });

  it('aparta la mano cuando la cadera se le echa encima', () => {
    const { posar, donde } = crear();
    for (const cadera_x of [0, 4, 8, 12]) {
      posar({ cadera_x, tronco_ladea: 10 });
      const [mano, muslo] = [donde('corazon_1_izq'), donde('muslo_izq')];
      expect(mano.x - muslo.x).toBeGreaterThan(0.12);
    }
  });

  it('la cabeza mira adonde se le dice aunque el tronco gire', () => {
    const { posar, giro } = crear();
    posar({ cabeza_gira: 25, cadera_gira: -10, tronco_gira: -12 });
    const mira = new Vector3(0, 0, 1).applyQuaternion(giro('cabeza'));
    expect(Math.atan2(mira.x, mira.z)).toBeCloseTo((25 * Math.PI) / 180, 4);
  });

  it('una postura y su espejo son simétricas', () => {
    const [uno, otro] = [crear(), crear()];
    const postura: Postura = { ...EN_LA_IZQUIERDA, codo_izq: 40, gira_izq: 20, talon_der: 8, puno_der: 10 };
    uno.posar(postura);
    otro.posar(espejo(postura));
    for (const hueso of ['mano', 'corazon_3', 'pierna', 'pie', 'clavicula'] as const) {
      const [a, b] = [uno.donde(`${hueso}_izq`), otro.donde(`${hueso}_der`)];
      expect(a.multiply(new Vector3(-1, 1, 1)).distanceTo(b)).toBeLessThan(1e-4);
    }
  });
});

describe('ademanes', () => {
  it.each(Object.entries(ADEMANES))('%s empieza y acaba en la postura de partida', (_, ademan) => {
    const curvas = Object.entries(ademan.curvas) as [Mando, readonly Clave[]][];
    for (const [, claves] of [...curvas, ['distrae', 'distrae' in ademan ? ademan.distrae : [[0, 0]]] as const]) {
      expect(recorrer(claves as readonly Clave[], 0)).toBe(0);
      expect(recorrer(claves as readonly Clave[], ademan.dura)).toBe(0);
      const momentos = (claves as readonly Clave[]).map(([momento]) => momento);
      expect(momentos).toEqual([...momentos].sort((a, b) => a - b));
      expect(momentos.at(-1)).toBeLessThanOrEqual(ademan.dura);
    }
  });
});

