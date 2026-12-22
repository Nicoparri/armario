import { useLoader } from '@react-three/fiber';
import { Mesh, MeshStandardMaterial, type Object3D } from 'three';
import { GLTFLoader, type GLTF } from 'three/addons/loaders/GLTFLoader.js';

const NUCLEO = 0.6;
const BORDE = 0.02;

/**
 * Dibuja en dos pasadas lo que lleva transparencia recortada (el pelo): primero el centro de cada
 * mechón, opaco, y encima sus bordes, translúcidos. Con una sola pasada quedaría dentado.
 */
const suavizarRecortes = (escena: Object3D) => {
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
    // Cuelga de la pieza original para ocultarse con ella.
    malla.add(new Mesh(malla.geometry, borde));
  }
};

/** Sin decodificador Draco: habría que descargarlo o incluirlo, y los modelos no lo usan. */
class CargadorDeModelos extends GLTFLoader {
  override load(
    url: string,
    alCargar: (gltf: GLTF) => void,
    ...resto: [((evento: ProgressEvent) => void)?, ((error: unknown) => void)?]
  ) {
    const preparar = (gltf: GLTF) => {
      suavizarRecortes(gltf.scene);
      alCargar(gltf);
    };
    super.load(url, preparar, ...resto);
  }
}

export const useModelo = (url: string) => useLoader(CargadorDeModelos, url).scene;

export const olvidarModelo = (url: string) => useLoader.clear(CargadorDeModelos, url);
