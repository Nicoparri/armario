import type { NombreDeAdeman } from './ademanes';
import { balancear, Inercia, Mirada, Parpadeo, Peso, Repertorio, Respiracion, type Direccion } from './capas';
import { azar } from './curvas';
import { enCero, type Mandos } from './mandos';
import { POSES, type Pose } from './posturas';

/**
 * Da vida al avatar mientras está de pie: respira, reparte su peso, mira a la cámara, parpadea y de vez
 * en cuando hace algún gesto. No sabe nada de huesos ni de tiempo real: solo dice cómo está el cuerpo.
 */
export class Animador {
  private readonly mandos = enCero();
  private readonly peso: Peso;
  private readonly respiracion: Respiracion;
  private readonly mirada: Mirada;
  private readonly parpadeo: Parpadeo;
  private readonly repertorio: Repertorio;
  private readonly inercia = new Inercia();
  private reloj = 0;
  private pose: Pose | null = null;

  constructor(semilla: number) {
    const dado = azar(semilla);
    this.peso = new Peso(dado);
    this.respiracion = new Respiracion(dado);
    this.mirada = new Mirada(dado);
    this.parpadeo = new Parpadeo(dado);
    this.repertorio = new Repertorio(dado);
  }

  pedir(ademan: NombreDeAdeman) {
    if (!this.pose) this.repertorio.pedir(ademan);
  }

  /** Se queda en una pose, respirando y mirando a la cámara. Con `null` vuelve a ir a su aire. */
  adoptar(pose: Pose | null) {
    if (pose === this.pose) return;
    this.pose = pose;
    if (pose) this.repertorio.cortar();
    this.peso.adoptar(pose && POSES[pose]);
  }

  /** Está haciendo algo que merece verse con todos los fotogramas. */
  get ocupado() {
    return this.repertorio.ocupado || this.peso.cambiando;
  }

  /** Sin movimiento: la pose elegida o la natural, tal cual. */
  detener(): Mandos {
    this.peso.acabar();
    return Object.assign(this.mandos, enCero(), POSES[this.pose ?? 'natural']);
  }

  avanzar(segundos: number, camara: Direccion): Mandos {
    const { mandos, peso, respiracion, mirada, parpadeo, repertorio } = this;
    this.reloj += segundos;
    // Mientras hace un gesto no cambia el peso. Posando no hace ninguno.
    repertorio.avanzar(segundos, !this.pose);
    peso.avanzar(segundos, !repertorio.ocupado);
    respiracion.avanzar(segundos);
    mirada.avanzar(segundos, camara, repertorio.atencion);
    parpadeo.avanzar(segundos, mirada.salto);

    for (const mando of Object.keys(mandos)) mandos[mando as keyof Mandos] = 0;
    peso.sumar(mandos);
    respiracion.sumar(mandos);
    balancear(mandos, this.reloj);
    mirada.sumar(mandos);
    repertorio.sumar(mandos);
    parpadeo.sumar(mandos);
    this.inercia.aplicar(mandos, segundos);
    return mandos;
  }
}
