import { Vector3, type PerspectiveCamera } from 'three';

/** Pupila del objetivo, en metros: la de un 85 mm a f/2, el de los retratos de cuerpo entero. */
export const APERTURA = 0.0425;

/** Distancia a la que se enfocó al desenfocar los panoramas. Más cerca, el fondo se emborrona más. */
export const ENFOQUE_HORNEADO = 4.5;

/** Lo lejos que está el avatar en la dirección en la que se mira: ahí es donde se enfoca. */
export function distanciaDeEnfoque(camara: PerspectiveCamera): number {
  const { x, z } = camara.getWorldDirection(new Vector3());
  const { position } = camara;
  return Math.max(0.5, -(position.x * x + position.z * z) / Math.max(x * x + z * z, 1e-4));
}

/** Vueltas que ha dado la cámara alrededor del avatar. 0 = de frente. */
export const azimutDe = ({ position }: PerspectiveCamera) => Math.atan2(position.x, position.z);

/** Ángulo, en radianes, del círculo en el que se convierte un punto que está a `lejos` metros. */
export const DESENFOQUE = /* glsl */ `
  uniform float foco;
  uniform float apertura;
  float desenfocar(float lejos) {
    return apertura * abs(1.0 / foco - 1.0 / max(lejos, 0.05));
  }`;
