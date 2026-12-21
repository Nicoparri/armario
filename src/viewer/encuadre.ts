import { MathUtils, Vector3, type Box3, type PerspectiveCamera } from 'three';

const MARGEN = 1.15;

/** Coloca la cámara de frente para que quepa toda la caja. Devuelve el punto al que mira. */
export function encuadrar(camara: PerspectiveCamera, caja: Box3): Vector3 {
  const centro = caja.getCenter(new Vector3());
  const medida = caja.getSize(new Vector3());

  const tangente = Math.tan(MathUtils.degToRad(camara.fov) / 2);
  const mitad = Math.max(medida.y / 2, medida.x / 2 / camara.aspect);
  const distancia = (mitad / tangente) * MARGEN + medida.z / 2;

  camara.position.set(centro.x, centro.y, centro.z + distancia);
  camara.near = distancia / 100;
  camara.far = distancia * 100;
  camara.lookAt(centro);
  camara.updateProjectionMatrix();
  camara.updateMatrixWorld();
  return centro;
}
