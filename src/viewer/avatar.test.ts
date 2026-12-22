/** @jest-environment node */
import { BoxGeometry, Color, Group, Mesh, MeshStandardMaterial, type Object3D } from 'three';

import { componer, medirApoyo, type Avatar, type AvatarCargado } from './avatar';

const malla = (nombre: string, y = 1, material = new MeshStandardMaterial()) => {
  const nodo = new Mesh(new BoxGeometry(0.1, 0.1, 0.3), material);
  nodo.name = nombre;
  nodo.position.y = y;
  return nodo;
};
const ancla = (nombre: string, y: number, escala = 1) => {
  const nodo = new Group();
  nodo.name = nombre;
  nodo.position.set(0, y, 0);
  nodo.scale.setScalar(escala);
  return nodo;
};

function crearManiqui() {
  const piel = new MeshStandardMaterial({ name: 'piel', color: new Color(0.5, 0.4, 0.3) });
  piel.userData.color_medio = 0.5;
  const maniqui = new Group().add(
    malla('cabeza', 1.7, piel),
    malla('torso', 1.2, piel),
    malla('pie_izq', 0.05, piel),
    malla('pie_der', 0.05, piel),
    ancla('anchor_gorra', 1.7),
    ancla('anchor_muneca_izq', 1),
  );
  return { maniqui, piel };
}

function crearCabeza() {
  const cabeza = malla('cabeza', 1.7);
  cabeza.userData.tono_piel = '#808080';
  return new Group().add(cabeza, malla('pelo_superior', 1.8), ancla('anchor_gorra', 1.75, 1.1));
}

const montar = (
  maniqui: Object3D,
  {
    ocultos = [],
    cabeza = null,
    piezas = [],
  }: Partial<Pick<Avatar, 'ocultos'> & Pick<AvatarCargado, 'cabeza' | 'piezas'>> = {},
) =>
  componer({
    avatar: { maniqui: '', cabeza: null, ocultos, piezas: [] },
    maniqui,
    cabeza,
    piezas,
  });

const pieza = (escena: Object3D, resto: Partial<AvatarCargado['piezas'][number]> = {}) => ({
  id: 'x',
  modelo: '',
  ocultos: [],
  escena,
  ...resto,
});

const visibles = (figura: Object3D) => {
  const nombres: string[] = [];
  figura.traverseVisible(({ name, type }) => {
    if (type === 'Mesh') nombres.push(name);
  });
  return nombres.sort();
};

describe('componer', () => {
  it('oculta lo que tapa la ropa y no deja rastro al quitarla', () => {
    const { maniqui } = crearManiqui();
    const camiseta = new Group().add(malla('prenda_torso'), malla('prenda_manga_izq'));
    const debajo = pieza(camiseta, { ocultos: ['prenda_manga_izq'] });

    const vestido = montar(maniqui, { ocultos: ['torso'], piezas: [debajo] });
    expect(visibles(vestido)).toEqual(['cabeza', 'pie_der', 'pie_izq', 'prenda_torso']);

    expect(visibles(montar(maniqui, { piezas: [pieza(camiseta)] }))).toContain('prenda_manga_izq');
    expect(visibles(montar(maniqui))).toEqual(['cabeza', 'pie_der', 'pie_izq', 'torso']);
  });

  it('la cabeza importada sustituye a la del maniquí y le da su tono de piel', () => {
    const { maniqui, piel } = crearManiqui();
    const original = piel.color.clone();
    const cabeza = crearCabeza();

    const figura = montar(maniqui, { cabeza });
    expect(visibles(figura).filter((nombre) => nombre === 'cabeza')).toHaveLength(1);
    const esperado = new Color('#808080').multiplyScalar(2);
    expect(piel.color.toArray()).toEqual(esperado.toArray());

    // Repetirlo no lo aclara más, y al quitarla vuelve el tono original.
    montar(maniqui, { cabeza });
    expect(piel.color.toArray()).toEqual(esperado.toArray());
    montar(maniqui);
    expect(piel.color.toArray()).toEqual(original.toArray());
  });

  it('una gorra oculta el pelo de arriba', () => {
    const { maniqui } = crearManiqui();
    const figura = montar(maniqui, { cabeza: crearCabeza(), ocultos: ['pelo_superior'] });
    expect(visibles(figura)).not.toContain('pelo_superior');
  });

  it('cuelga los accesorios de su ancla: la de la cabeza importada o la del maniquí', () => {
    const { maniqui } = crearManiqui();
    const gorra = new Group();
    const reloj = new Group();
    const piezas = [
      pieza(gorra, { ancla: 'anchor_gorra' }),
      pieza(reloj, { ancla: 'anchor_muneca_izq' }),
    ];
    montar(maniqui, { piezas });
    expect(gorra.parent?.position.y).toBe(1.7);

    montar(maniqui, { cabeza: crearCabeza(), piezas });
    expect(gorra.parent?.position.y).toBe(1.75);
    expect(gorra.parent?.scale.x).toBe(1.1);
    expect(reloj.parent?.position.y).toBe(1);
  });
});

describe('medirApoyo', () => {
  it('el suelo está bajo la suela, y bajo el pie al descalzarse', () => {
    const { maniqui } = crearManiqui();
    const zapatillas = new Group().add(malla('calzado_izq', 0.02), malla('calzado_der', 0.02));
    const calzado = montar(maniqui, { piezas: [pieza(zapatillas)], ocultos: ['pie_izq', 'pie_der'] });
    expect(medirApoyo(calzado).suelo).toBeCloseTo(-0.03);
    expect(medirApoyo(calzado).pies).toHaveLength(2);
    expect(medirApoyo(montar(maniqui)).suelo).toBeCloseTo(0);
  });
});
