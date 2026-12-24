import type { PerspectiveCamera } from 'three';

import {
  acercar,
  colocarCamara,
  desplazar,
  enfocar,
  girar,
  limitar,
  mirarZona,
  SIN_MARGENES,
  suavizar,
  ventanaDe,
  vistaInicial,
  volver,
  type Encuadre,
  type Margenes,
  type Medida,
  type Motivo,
  type Ventana,
  type Vista,
  type Zona,
} from './orbita';

/** Sitio para el avatar con pelo, gorra y suelas: fijo, para que no salte al cambiar de ropa. */
const UNO: Motivo = { suelo: -0.05, alto: 1.95, ancho: 1.12 };
/** Metros entre dos avatares, uno al lado del otro: caben los brazos de los dos al girar. */
export const SEPARACION = 0.94;
const DOS: Motivo = { ...UNO, ancho: SEPARACION + 0.86 };

const DE_LA_VISTA = { ritmo: 14, tolerancia: 5e-4 };
/** Más despacio cuando la mueve la app: se tiene que poder seguir con la mirada. */
const DE_UN_VIAJE = { ritmo: 5, tolerancia: 5e-4 };
const DE_LOS_MARGENES = { ritmo: 9, tolerancia: 0.5 };
/** Lo que tarda en pararse el giro al soltarlo. */
const ROCE = 3.2;

/**
 * Cámara que gira alrededor del avatar: los gestos cambian la vista deseada y ella la alcanza. Con
 * dos avatares se queda de frente y son ellos los que giran, cada uno en su sitio.
 */
export class Mirador {
  private motivo = UNO;
  private lienzo: Medida = { ancho: 1, alto: 1 };
  private margenes = SIN_MARGENES;
  private margenesDeseados = SIN_MARGENES;
  private actual: Vista = vistaInicial(UNO);
  private deseada: Vista = this.actual;
  private ritmo = DE_LA_VISTA;
  /** Radianes por segundo que sigue girando después de soltarlo. */
  private impulso = 0;

  /** La del lienzo, en píxeles de CSS. */
  get medida(): Medida {
    return this.lienzo;
  }

  get ventana(): Ventana {
    return ventanaDe(this.lienzo, this.margenes);
  }

  private get encuadre(): Encuadre {
    const { ancho, alto } = this.ventana;
    return { ...this.motivo, aspecto: ancho / alto };
  }

  /** Hacia dónde miran los avatares, en radianes. */
  get giroDeLosAvatares(): number {
    return this.motivo === DOS ? -this.actual.azimut : 0;
  }

  /** No está acercado a nada, o va camino de no estarlo. */
  get entero(): boolean {
    return this.deseada.zoom <= 1;
  }

  private pedir(vista: Vista, ritmo = DE_LA_VISTA) {
    this.deseada = limitar(vista, this.encuadre);
    this.ritmo = ritmo;
    this.impulso = 0;
  }

  /** Altura señalada, respecto a la ventana: -1 abajo, 1 arriba. */
  private puntero(y: number): number {
    const { ventana } = this;
    return (2 * (ventana.y - y)) / ventana.alto;
  }

  /** Las distancias de los gestos, en píxeles del lienzo. */
  girar(dx: number, dy: number) {
    const { alto } = this.lienzo;
    this.pedir(girar(this.deseada, dx / alto, dy / alto));
  }

  /** Al soltarlo en marcha sigue girando y se va parando. `velocidad`, en píxeles por segundo. */
  soltar(velocidad: number) {
    this.impulso = (-velocidad / this.lienzo.alto) * 5;
  }

  desplazar(dy: number) {
    this.pedir(desplazar(this.deseada, dy / this.ventana.alto, this.encuadre));
  }

  acercar(factor: number, y = this.ventana.y) {
    this.pedir(acercar(this.deseada, factor, this.puntero(y), this.encuadre));
  }

  volver() {
    this.pedir(volver(this.deseada, this.motivo), DE_UN_VIAJE);
  }

  /** Enseña una parte del cuerpo; con `null`, el avatar entero. No cambia el lado que se ve. */
  mirar(zona: Zona | null) {
    const { deseada, encuadre } = this;
    const vista = zona
      ? mirarZona(deseada, zona, encuadre)
      : { ...vistaInicial(this.motivo), azimut: deseada.azimut };
    this.pedir(vista, DE_UN_VIAJE);
  }

  /** Dos toques: acerca a lo señalado, o vuelve a mostrarlo entero. */
  alternarZoom(y: number) {
    if (this.deseada.zoom > 1.2) this.mirar(null);
    else this.pedir(enfocar(this.deseada, 2.8, this.puntero(y), this.encuadre), DE_UN_VIAJE);
  }

  medir(lienzo: Medida) {
    if (lienzo.ancho === this.lienzo.ancho && lienzo.alto === this.lienzo.alto) return;
    this.lienzo = lienzo;
    this.deseada = limitar(this.deseada, this.encuadre);
  }

  /** Lo que tapan ahora los paneles: el avatar se centra en lo que queda libre. */
  tapar(margenes: Margenes, deGolpe = false) {
    this.margenesDeseados = margenes;
    if (deGolpe) this.margenes = margenes;
  }

  /** Cuántos avatares hay. El cambio es inmediato: quien lo pide lo disimula. */
  enmarcar(cuantos: number) {
    const motivo = cuantos > 1 ? DOS : UNO;
    if (motivo === this.motivo) return;
    this.motivo = motivo;
    this.actual = this.deseada = vistaInicial(motivo);
    this.impulso = 0;
  }

  /** Avanza un fotograma. Devuelve si la cámara sigue en movimiento. */
  avanzar(segundos: number, quieto: boolean): boolean {
    if (quieto) this.impulso = 0;
    if (this.impulso) {
      this.deseada = { ...this.deseada, azimut: this.deseada.azimut + this.impulso * segundos };
      this.impulso *= Math.exp(-segundos * ROCE);
      if (Math.abs(this.impulso) < 0.02) this.impulso = 0;
    }
    this.margenes = quieto
      ? this.margenesDeseados
      : suavizar(this.margenes, this.margenesDeseados, segundos, DE_LOS_MARGENES);
    this.actual = quieto
      ? this.deseada
      : suavizar(this.actual, this.deseada, segundos, this.ritmo);
    return (
      this.impulso !== 0 ||
      this.actual !== this.deseada ||
      this.margenes !== this.margenesDeseados
    );
  }

  private get vista(): Vista {
    return this.motivo === DOS ? { ...this.actual, azimut: 0 } : this.actual;
  }

  colocar(camara: PerspectiveCamera) {
    colocarCamara(camara, this.vista, this.encuadre, this.lienzo, this.ventana);
  }

  /** Lo mismo que se ve por la ventana, en una imagen de otro tamaño y con esos márgenes libres. */
  colocarParaFoto(camara: PerspectiveCamera, medida: Medida, margenes = SIN_MARGENES) {
    colocarCamara(camara, this.vista, this.encuadre, medida, ventanaDe(medida, margenes));
  }
}
