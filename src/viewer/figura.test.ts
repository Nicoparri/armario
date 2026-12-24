/** @jest-environment node */
import {
  Color,
  Group,
  Mesh,
  MeshStandardMaterial,
  SkinnedMesh,
  Vector3,
  type Object3D,
} from 'three';

import type { Avatar, AvatarCargado } from './avatar';
import { Figura } from './figura';
import { ancla, crearModelo, pieza, piezaRigida } from './maniqui-de-prueba';
import { nodoDe } from './movimiento/huesos';
import { enCero } from './movimiento/mandos';

function crearManiqui() {
  const piel = new MeshStandardMaterial({ name: 'piel', color: new Color(0.5, 0.4, 0.3) });
  piel.userData.color_medio = 0.5;
  const maniqui = crearModelo(
    piezaRigida('cabeza', 1.7, piel),
    pieza('torso', 1.2, piel),
    pieza('pie_izq', 0.05, piel),
    pieza('pie_der', 0.05, piel),
    ancla('anchor_gorra', 1.7),
    ancla('anchor_muneca_izq', 1),
  );
  return { maniqui, piel };
}

function crearCabeza() {
  const cabeza = piezaRigida('cabeza', 1.7);
  cabeza.userData.tono_piel = '#808080';
  cabeza.morphTargetDictionary = { parpadeo: 0 };
  cabeza.morphTargetInfluences = [0];
  return new Group().add(
    cabeza,
    piezaRigida('pelo_superior', 1.8),
    ancla('ojo_izq', 1.7),
    ancla('anchor_gorra', 1.75, 1.1),
  );
}

type Piezas = AvatarCargado['piezas'];

const vestir = (
  maniqui: Object3D,
  {
    ocultos = [],
    cabeza = null,
    piezas = [],
  }: Partial<Pick<Avatar, 'ocultos'> & Pick<AvatarCargado, 'cabeza' | 'piezas'>> = {},
) =>
  new Figura({
    avatar: { maniqui: '', cabeza: null, ocultos, piezas: [] },
    maniqui,
    cabeza,
    piezas,
  });

const prenda = (escena: Object3D, resto: Partial<Piezas[number]> = {}): Piezas[number] => ({
  id: 'x',
  hueco: 'superior',
  modelo: '',
  capa: 0,
  ocultos: [],
  escena,
  ...resto,
});

const visibles = ({ grupo }: Figura) => {
  const nombres: string[] = [];
  grupo.traverseVisible((nodo) => {
    if (nodo instanceof Mesh) nombres.push(nodo.name);
  });
  return nombres.sort();
};

const dondeEsta = (figura: Figura, objeto: Object3D) => {
  figura.grupo.updateMatrixWorld(true);
  return objeto.getWorldPosition(new Vector3());
};

describe('Figura', () => {
  it('oculta lo que tapa la ropa sin tocar los modelos compartidos', () => {
    const { maniqui } = crearManiqui();
    const camiseta = crearModelo(pieza('prenda_torso'), pieza('prenda_manga_izq'));
    const debajo = prenda(camiseta, { ocultos: ['prenda_manga_izq'] });

    const vestida = vestir(maniqui, { ocultos: ['torso'], piezas: [debajo] });
    expect(visibles(vestida)).toEqual(['cabeza', 'pie_der', 'pie_izq', 'prenda_torso']);

    expect(visibles(vestir(maniqui, { piezas: [prenda(camiseta)] }))).toContain('prenda_manga_izq');
    expect(visibles(vestir(maniqui))).toEqual(['cabeza', 'pie_der', 'pie_izq', 'torso']);
  });

  it('la cabeza importada sustituye a la del maniquí y le da su tono de piel', () => {
    const { maniqui, piel } = crearManiqui();
    const original = piel.color.clone();
    const cabeza = crearCabeza();

    const figura = vestir(maniqui, { cabeza });
    expect(visibles(figura).filter((nombre) => nombre === 'cabeza')).toHaveLength(1);
    const esperado = new Color('#808080').multiplyScalar(2);
    expect(piel.color.toArray()).toEqual(esperado.toArray());

    // Repetirlo no lo aclara más, y al quitarla vuelve el tono original.
    vestir(maniqui, { cabeza });
    expect(piel.color.toArray()).toEqual(esperado.toArray());
    vestir(maniqui);
    expect(piel.color.toArray()).toEqual(original.toArray());
  });

  it('una gorra oculta el pelo de arriba', () => {
    const { maniqui } = crearManiqui();
    const figura = vestir(maniqui, { cabeza: crearCabeza(), ocultos: ['pelo_superior'] });
    expect(visibles(figura)).not.toContain('pelo_superior');
  });

  it('cuelga los accesorios de su ancla, y la cabeza importada trae las suyas', () => {
    const { maniqui } = crearManiqui();
    const gorra = new Group().add(piezaRigida('gorra', 0));
    const reloj = new Group().add(piezaRigida('reloj', 0));
    const piezas = [
      prenda(gorra, { ancla: 'anchor_gorra' }),
      prenda(reloj, { ancla: 'anchor_muneca_izq' }),
    ];
    const suya = vestir(maniqui, { piezas });
    const nodo = suya.grupo.getObjectByName('gorra')!;
    expect(dondeEsta(suya, nodo).y).toBeCloseTo(1.7 + suya.grupo.position.y);
    expect(dondeEsta(suya, suya.grupo.getObjectByName('reloj')!).y).toBeCloseTo(
      1 + suya.grupo.position.y,
    );

    const importada = vestir(maniqui, { cabeza: crearCabeza(), piezas });
    const otro = importada.grupo.getObjectByName('gorra')!;
    expect(dondeEsta(importada, otro).y).toBeCloseTo(1.75 + importada.grupo.position.y);
    expect(otro.getWorldScale(new Vector3()).x).toBeCloseTo(1.1);
  });

  it('pone las suelas en el suelo, o los pies al descalzarse', () => {
    const { maniqui } = crearManiqui();
    const zapatillas = crearModelo(pieza('calzado_izq', 0.02), pieza('calzado_der', 0.02));
    expect(vestir(maniqui).grupo.position.y).toBeCloseTo(0);
    const calzada = vestir(maniqui, {
      piezas: [prenda(zapatillas)],
      ocultos: ['pie_izq', 'pie_der'],
    });
    expect(calzada.grupo.position.y).toBeCloseTo(0.03);
  });

  it('el cuerpo y la ropa se mueven con los mismos huesos, y dos avatares con distintos', () => {
    const { maniqui } = crearManiqui();
    const camiseta = crearModelo(pieza('prenda_torso'));
    const [a, b] = [1, 2].map(() => vestir(maniqui, { piezas: [prenda(camiseta)] }));
    const armazones = (figura: Figura) => {
      const suyos = new Set<unknown>();
      figura.grupo.traverse((nodo) => {
        if (nodo instanceof SkinnedMesh) suyos.add(nodo.skeleton);
      });
      return [...suyos];
    };
    expect(armazones(a)).toHaveLength(1);
    expect(armazones(b)).toHaveLength(1);
    expect(armazones(a)[0]).not.toBe(armazones(b)[0]);

    a.posar({ ...enCero(), cabeza_gira: 30 });
    b.posar(enCero());
    const giro = ({ grupo }: Figura) => grupo.getObjectByName(nodoDe('cabeza'))!.quaternion.y;
    expect(giro(a)).toBeGreaterThan(0.1);
    expect(giro(b)).toBeCloseTo(0);
    expect(maniqui.getObjectByName(nodoDe('cabeza'))!.quaternion.y).toBe(0);
  });

  it('gira la cabeza, los ojos y los párpados de quien los tiene', () => {
    const { maniqui } = crearManiqui();
    const figura = vestir(maniqui, { cabeza: crearCabeza() });
    figura.posar({ ...enCero(), cabeza_gira: 40, ojos_gira: 10, parpado: 0.5 });
    const cabeza = figura.grupo.getObjectByName('cabeza') as Mesh;
    expect(cabeza.morphTargetInfluences).toEqual([0.5]);
    expect(figura.grupo.getObjectByName('ojo_izq')!.rotation.y).toBeCloseTo(Math.PI / 18);
    const mira = cabeza.getWorldDirection(new Vector3());
    expect(Math.atan2(mira.x, mira.z)).toBeCloseTo((40 * Math.PI) / 180);
  });
});
