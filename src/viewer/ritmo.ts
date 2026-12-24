/** Milisegundos entre dos fotogramas. */
const FLUIDO = 1000 / 60;
const EN_REPOSO = 1000 / 30;
/** Los avisos del navegador no llegan clavados. */
const HOLGURA = 4;
/** Después de una pausa no se intenta recuperar lo perdido: daría un salto. */
const AVANCE_MAXIMO = 1000 / 15;
/** Sin que nadie toque nada en este tiempo, el avatar se queda quieto y deja de gastar batería. */
const PACIENCIA = 3 * 60_000;

/** Resoluciones, en píxeles de imagen por cada uno de CSS. */
const NIVELES = [2, 1.6, 1.3, 1];
/** Por encima de esto no llega a los 30 por segundo y se nota. */
const LENTO = 38;
/** Milisegundos seguidos de lentitud que no son ya un tropiezo. */
const AGUANTE = 1800;

/** Lo que ya se sabe del dispositivo sirve aunque haya que volver a montar el lienzo. */
let nivelDelDispositivo = 0;

/**
 * Decide cuándo toca pintar y con cuánta resolución. En un móvil, con el avatar solo respirando,
 * basta con la mitad de los fotogramas; al tocarlo, todos.
 */
export class Ritmo {
  private pintado = -Infinity;
  private tocado = 0;
  private media = 0;
  private lentitud = 0;
  private nivel = nivelDelDispositivo;

  constructor(
    private readonly tactil: boolean,
    private readonly densidad: number,
  ) {}

  /** Alguien está usando la app. */
  tocar(ahora: number) {
    this.tocado = ahora;
  }

  descansa(ahora: number): boolean {
    return ahora - this.tocado > PACIENCIA;
  }

  /** Segundos que hay que avanzar en este aviso del navegador; 0 si todavía no toca pintar. */
  marcar(ahora: number, conPrisa: boolean): number {
    const pasado = ahora - this.pintado;
    const cada = this.tactil && !conPrisa ? EN_REPOSO : FLUIDO;
    if (pasado < cada - HOLGURA) return 0;
    this.pintado = ahora;
    this.medir(pasado);
    return Math.min(pasado, AVANCE_MAXIMO) / 1000;
  }

  private medir(pasado: number) {
    // Un hueco así es una pausa, no un equipo lento.
    if (pasado > 400) {
      this.media = this.lentitud = 0;
      return;
    }
    this.media += (pasado - this.media) * 0.12;
    this.lentitud = this.media > LENTO ? this.lentitud + pasado : 0;
    if (this.lentitud < AGUANTE || this.nivel === NIVELES.length - 1) return;
    this.nivel = nivelDelDispositivo = this.nivel + 1;
    this.media = this.lentitud = 0;
  }

  get resolucion(): number {
    return Math.min(this.densidad, NIVELES[this.nivel]);
  }
}
