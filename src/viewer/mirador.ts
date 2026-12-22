import type { PerspectiveCamera } from 'three';

import {
  acercar,
  colocarCamara,
  desplazar,
  enfocar,
  girar,
  limitar,
  suavizar,
  vistaInicial,
  volver,
  type Encuadre,
  type Vista,
} from './orbita';

/** Sitio para el maniquí con pelo, gorra y suelas: fijo, para que no salte al cambiar de ropa. */
const FIGURA = { suelo: -0.05, alto: 1.9, ancho: 1.12 };

/** Cámara que gira alrededor del avatar: los gestos cambian la vista deseada y ella la alcanza. */
export class Mirador {
  private encuadre: Encuadre = { ...FIGURA, aspecto: 1 };
  private actual: Vista = vistaInicial(this.encuadre);
  private deseada: Vista = this.actual;
  private reinicios = 0;

  private pedir(vista: Vista) {
    this.deseada = limitar(vista, this.encuadre);
  }

  girar(dx: number, dy: number) {
    this.pedir(girar(this.deseada, dx, dy));
  }

  desplazar(dy: number) {
    this.pedir(desplazar(this.deseada, dy, this.encuadre));
  }

  acercar(factor: number, puntero: number) {
    this.pedir(acercar(this.deseada, factor, puntero, this.encuadre));
  }

  volver() {
    this.pedir(volver(this.deseada, this.encuadre));
  }

  /** Vuelve solo si se ha pedido otra vez: al recuperar el lienzo se conserva la vista. */
  atender(reinicios: number) {
    if (reinicios === this.reinicios) return;
    this.reinicios = reinicios;
    this.volver();
  }

  /** Dos toques: acerca a lo señalado, o vuelve a mostrarlo entero. */
  alternarZoom(puntero: number) {
    const { azimut, zoom } = this.deseada;
    if (zoom > 1.2) this.pedir({ ...volver(this.deseada, this.encuadre), azimut });
    else this.pedir(enfocar(this.deseada, 2.8, puntero, this.encuadre));
  }

  /** Avanza un fotograma. Devuelve si la cámara sigue en movimiento. */
  avanzar(
    camara: PerspectiveCamera,
    aspecto: number,
    segundos: number,
    sinMovimiento: boolean,
  ): boolean {
    if (aspecto !== this.encuadre.aspecto) {
      this.encuadre = { ...FIGURA, aspecto };
      this.pedir(this.deseada);
    }
    this.actual = sinMovimiento ? this.deseada : suavizar(this.actual, this.deseada, segundos);
    colocarCamara(camara, this.actual, this.encuadre);
    return this.actual !== this.deseada;
  }
}
