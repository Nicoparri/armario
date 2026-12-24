import {
  Mesh,
  MeshStandardMaterial,
  Texture,
  type Group,
  type Material,
  type Object3D,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

/** Con más modelos abiertos a la vez, Safari puede cerrar la app por falta de memoria. */
const LIMITE = 12;

const NUCLEO = 0.6;
const BORDE = 0.02;

/**
 * Dibuja en dos pasadas lo que lleva transparencia recortada (el pelo): primero el centro de cada
 * mechón, opaco, y encima sus bordes, translúcidos. Con una sola pasada quedaría dentado.
 */
function suavizarRecortes(escena: Object3D) {
  const recortadas: Mesh<Mesh['geometry'], MeshStandardMaterial>[] = [];
  escena.traverse((objeto) => {
    if (!(objeto instanceof Mesh) || !(objeto.material instanceof MeshStandardMaterial)) return;
    const { alphaTest, transparent } = objeto.material;
    if (alphaTest > 0 && !transparent) recortadas.push(objeto);
  });
  const bordes = new Map<MeshStandardMaterial, MeshStandardMaterial>();
  for (const malla of recortadas) {
    const nucleo = malla.material;
    let borde = bordes.get(nucleo);
    if (!borde) {
      borde = nucleo.clone();
      borde.transparent = true;
      borde.depthWrite = false;
      borde.alphaTest = BORDE;
      nucleo.alphaTest = NUCLEO;
      bordes.set(nucleo, borde);
    }
    // Es otra igual, para que también pestañee, y cuelga de la original para ocultarse con ella.
    const contorno = malla.clone(false);
    contorno.material = borde;
    contorno.position.set(0, 0, 0);
    contorno.quaternion.identity();
    contorno.scale.setScalar(1);
    contorno.castShadow = false;
    malla.add(contorno);
  }
}

const PROYECCION = '#include <project_vertex>';
const PROYECCION_ADELANTADA = `${PROYECCION}
  vec4 adelantado = projectionMatrix * vec4( mvPosition.xyz * ( 1.0 - ADELANTO / length( mvPosition.xyz ) ), 1.0 );
  gl_Position.z = adelantado.z / adelantado.w * gl_Position.w;`;

const adelantarVertices: Material['onBeforeCompile'] = (sombreador) => {
  sombreador.vertexShader = sombreador.vertexShader.replace(PROYECCION, PROYECCION_ADELANTADA);
};

/**
 * Hace que una prenda tape lo que tiene justo debajo, como si estuviera unos milímetros más cerca de
 * la cámara, pero sin moverla: al andar o doblarse, lo de debajo la atraviesa un poco y no asoma.
 */
export function adelantar(prenda: Object3D, metros: number) {
  for (const material of materialesDe(prenda)) {
    material.defines = { ...material.defines, ADELANTO: metros.toFixed(4) };
    material.onBeforeCompile = adelantarVertices;
    material.needsUpdate = true;
  }
}

/**
 * Unas piezas dan sombra a otras: el bajo sobre el pantalón, el mentón sobre el cuello. Las manos no:
 * de lado, la suya caería suelta en mitad del muslo, como una mancha.
 */
function darSombra(escena: Object3D) {
  escena.traverse((objeto) => {
    if (!(objeto instanceof Mesh)) return;
    objeto.castShadow = !objeto.name.startsWith('mano_');
    objeto.receiveShadow = true;
  });
}

export function materialesDe(escena: Object3D): Set<Material> {
  const materiales = new Set<Material>();
  escena.traverse((objeto) => {
    if (objeto instanceof Mesh) for (const m of [objeto.material].flat()) materiales.add(m);
  });
  return materiales;
}

const texturasDe = (material: Material) =>
  Object.values(material).filter((valor): valor is Texture => valor instanceof Texture);

/** Todas las que usa un modelo, sin repetir. */
export const texturasDelModelo = (escena: Object3D) =>
  new Set([...materialesDe(escena)].flatMap(texturasDe));

/** Los estampados se siguen leyendo cuando la tela queda de lado. */
function afinarTexturas(escena: Object3D) {
  for (const material of materialesDe(escena)) {
    for (const textura of texturasDe(material)) textura.anisotropy = 4;
  }
}

function liberar(escena: Object3D) {
  for (const material of materialesDe(escena)) {
    for (const textura of texturasDe(material)) textura.dispose();
    material.dispose();
  }
  escena.traverse((objeto) => {
    if (objeto instanceof Mesh) objeto.geometry.dispose();
  });
}

/** Sin decodificador Draco: habría que descargarlo o incluirlo, y los modelos no lo usan. */
const cargador = new GLTFLoader();

/** Del usado hace más tiempo al más reciente. */
const abiertos = new Map<string, Promise<Group>>();

export function cargarModelo(url: string): Promise<Group> {
  let modelo = abiertos.get(url);
  if (!modelo) {
    modelo = cargador.loadAsync(url).then(({ scene }) => {
      darSombra(scene);
      suavizarRecortes(scene);
      afinarTexturas(scene);
      return scene;
    });
    // Un fallo no se guarda: se puede volver a intentar.
    modelo.catch(() => abiertos.delete(url));
  }
  abiertos.delete(url);
  abiertos.set(url, modelo);
  return modelo;
}

export function olvidarModelo(url: string) {
  abiertos.get(url)?.then(liberar, () => {});
  abiertos.delete(url);
}

/** Cierra los modelos que llevan más tiempo sin usarse cuando hay demasiados. */
export function cerrarSobrantes(enUso: ReadonlySet<string>) {
  for (const url of [...abiertos.keys()]) {
    if (abiertos.size <= LIMITE) return;
    if (!enUso.has(url)) olvidarModelo(url);
  }
}

const cuandoEsteLibre = () =>
  new Promise<void>((seguir) => {
    if ('requestIdleCallback' in window) requestIdleCallback(() => seguir(), { timeout: 2000 });
    else setTimeout(seguir, 200);
  });

/** Abre modelos de uno en uno, sin estorbar, para que ponerse una prenda sea inmediato. */
export async function precargar(urls: readonly string[], cancelado: AbortSignal) {
  for (const url of urls) {
    await cuandoEsteLibre();
    if (cancelado.aborted || abiertos.size >= LIMITE) return;
    if (!abiertos.has(url)) await cargarModelo(url).catch(() => {});
  }
}
