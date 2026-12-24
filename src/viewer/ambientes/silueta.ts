import { Bone, Box3, Mesh, type Object3D } from 'three';

/** Hueco que ocupa lo que se ve. */
export function medirSilueta(figuras: Object3D): Box3 {
  figuras.updateWorldMatrix(true, true);
  const todo = new Box3();
  const caja = new Box3();
  figuras.traverseVisible((nodo) => {
    if (!(nodo instanceof Mesh)) return;
    // La de reposo: ajustarla a la postura obligaría a recorrer todos los vértices.
    if (!nodo.geometry.boundingBox) nodo.geometry.computeBoundingBox();
    todo.union(caja.copy(nodo.geometry.boundingBox).applyMatrix4(nodo.matrixWorld));
  });
  return todo;
}

/** Lo que mueve a las figuras: ellas mismas y sus huesos. */
export function articulacionesDe(figuras: Object3D): Object3D[] {
  const nodos = [figuras, ...figuras.children];
  figuras.traverse((nodo) => {
    if (nodo instanceof Bone) nodos.push(nodo);
  });
  return nodos;
}

/** Avisa de si algo se ha movido desde el último aviso, para no repetir un pase que saldría igual. */
export class Vigia {
  private nodos: Object3D[] = [];
  private antes = new Float32Array(0);

  /** `tolerancia`: metros, o radianes de giro, que no merecen un aviso. */
  constructor(private readonly tolerancia: number) {}

  vigilar(nodos: Object3D[]) {
    this.nodos = nodos;
    this.antes = new Float32Array(nodos.length * 16).fill(Infinity);
  }

  seHaMovido(): boolean {
    const { antes, tolerancia } = this;
    const movido = this.nodos.some(({ matrixWorld }, i) =>
      matrixWorld.elements.some((x, j) => !(Math.abs(x - antes[i * 16 + j]) <= tolerancia)),
    );
    if (movido) this.nodos.forEach(({ matrixWorld }, i) => antes.set(matrixWorld.elements, i * 16));
    return movido;
  }
}
