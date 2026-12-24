/** Segundos que tarda en ir y volver algo colgado de una percha. */
const PERIODO = 1.05;
/** Lo que pierde en cada ida y vuelta: se para en unos tres segundos. */
const ROCE = 0.13;
/** Radianes: la barra está llena y las perchas chocarían. */
const TOPE = 0.34;
const PASO = 1 / 120;
const QUIETO = { angulo: 0.0015, velocidad: 0.008 };

/** Una percha en su barra: un péndulo que se mueve cuando se mueve la barra o cuando se le da. */
export class Balanceo {
  private angulo = 0;
  private velocidad = 0;
  private readonly pulso: number;

  /** `caracter`, de 0 a 1: dos perchas no se balancean a la vez. */
  constructor(caracter: number) {
    this.pulso = ((2 * Math.PI) / PERIODO) * (0.86 + 0.28 * caracter);
  }

  /** Hacia dónde cuelga, en grados. Positivo, como las agujas del reloj. */
  get grados(): number {
    return (this.angulo * 180) / Math.PI;
  }

  /** Un golpe, en radianes por segundo. */
  empujar(golpe: number) {
    this.velocidad += golpe;
  }

  /** `tiron`: lo que acelera la barra, en radianes por segundo cada segundo. Devuelve si sigue. */
  avanzar(segundos: number, tiron: number): boolean {
    for (let falta = segundos; falta > 1e-6; falta -= PASO) {
      const paso = Math.min(falta, PASO);
      const fuerza =
        tiron - this.pulso ** 2 * Math.sin(this.angulo) - 2 * ROCE * this.pulso * this.velocidad;
      this.velocidad += fuerza * paso;
      this.angulo += this.velocidad * paso;
      if (Math.abs(this.angulo) > TOPE) {
        this.angulo = Math.sign(this.angulo) * TOPE;
        this.velocidad *= -0.25;
      }
    }
    if (Math.abs(this.angulo) > QUIETO.angulo || Math.abs(this.velocidad) > QUIETO.velocidad) {
      return true;
    }
    this.angulo = this.velocidad = 0;
    return tiron !== 0;
  }
}
