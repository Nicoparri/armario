import type { Object3D, PerspectiveCamera, Scene, WebGLRenderer } from 'three';

import type { Papel } from '@/theme/papel';

export type Cuadro = { renderer: WebGLRenderer; escena: Scene; camara: PerspectiveCamera };

/** Un sitio abierto. Nada de esto tiene reloj propio: una foto o una prueba se pueden repetir. */
export interface EscenaAmbiente {
  readonly id: string;
  /** Pone en la escena sus luces, su entorno y sus objetos. */
  montar(escena: Scene): void;
  desmontar(): void;
  /** Lo que da sombra y se refleja: uno o dos avatares. Llamar también cuando cambia la ropa. */
  ponerFiguras(figuras: Object3D | null): void;
  /** Solo lo usa el estudio: tono del papel. */
  tenir(papel: Papel): void;
  /** Gira el sitio y sus luces alrededor del avatar (radianes). */
  girar(angulo: number): void;
  /** Avanza lo que se mueve solo. `quieto` = sin animación. Devuelve si necesita otro fotograma. */
  avanzar(segundos: number, quieto: boolean): boolean;
  /** Pases previos (reflejo, contacto) y uniformes para esta cámara. Justo antes de cada `render`. */
  preparar(cuadro: Cuadro): void;
  /** Libera texturas, buffers y geometrías. */
  liberar(): void;
}
