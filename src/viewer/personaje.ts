import { Group, MathUtils, Vector3 } from 'three';

import type { AvatarCargado } from './avatar';
import { Figura } from './figura';
import type { NombreDeAdeman } from './movimiento/ademanes';
import { Animador } from './movimiento/animador';
import type { Direccion } from './movimiento/capas';
import type { Hueso } from './movimiento/huesos';
import { enCero, type Mandos } from './movimiento/mandos';
import type { Pose } from './movimiento/posturas';

/** De la articulación de la cabeza a los ojos, en metros. */
const HASTA_LOS_OJOS = new Vector3(0, 0.06, 0.08);

const punto = new Vector3();

/** Un avatar que se mueve. Al cambiar de ropa sigue con lo que estuviera haciendo. */
export class Personaje extends Group {
  private readonly animador: Animador;
  private figura: Figura | null = null;
  private mandos: Mandos = enCero();

  constructor(semilla: number) {
    super();
    this.animador = new Animador(semilla);
  }

  vestir(cargado: AvatarCargado) {
    // Primero la nueva: si algo falla, se queda la que había.
    const figura = new Figura(cargado);
    this.figura?.liberar();
    this.figura = figura;
    figura.posar(this.mandos);
    this.add(figura.grupo);
  }

  /** Hacia dónde le queda la cámara, visto desde sus ojos. */
  private buscar(camara: Vector3): Direccion {
    const ojos = this.figura!.esqueleto.lugares.cabeza;
    this.worldToLocal(punto.copy(camara)).sub(ojos).sub(HASTA_LOS_OJOS);
    return {
      gira: MathUtils.radToDeg(Math.atan2(punto.x, punto.z)),
      inclina: MathUtils.radToDeg(Math.atan2(-punto.y, Math.hypot(punto.x, punto.z))),
    };
  }

  avanzar(segundos: number, camara: Vector3, quieto: boolean) {
    if (!this.figura) return;
    this.updateMatrixWorld();
    const { animador } = this;
    this.mandos = quieto ? animador.detener() : animador.avanzar(segundos, this.buscar(camara));
    this.figura.posar(this.mandos);
  }

  /** En una foto nadie sale con los ojos cerrados. */
  abrirLosOjos() {
    this.figura?.posar({ ...this.mandos, parpado: 0 });
  }

  pedir(ademan: NombreDeAdeman) {
    this.animador.pedir(ademan);
  }

  adoptar(pose: Pose | null) {
    this.animador.adoptar(pose);
  }

  /** Está haciendo algo que merece verse con todos los fotogramas. */
  get ocupado(): boolean {
    return this.animador.ocupado;
  }

  /** Dónde está ahora un punto del cuerpo, dado respecto a un hueso. */
  situar(hueso: Hueso, desvio: readonly [number, number, number], destino: Vector3): Vector3 {
    destino.set(...desvio);
    return this.figura?.esqueleto.huesos[hueso].localToWorld(destino) ?? destino;
  }

  liberar() {
    this.figura?.liberar();
    this.figura = null;
    this.removeFromParent();
  }
}
