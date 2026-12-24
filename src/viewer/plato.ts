import {
  Group,
  PerspectiveCamera,
  Scene,
  Vector2,
  Vector3,
  type Object3D,
  type WebGLRenderer,
} from 'three';

import type { Hueco } from '@/catalog/tipos';
import type { Papel } from '@/theme/papel';
import { abrirAmbiente } from './ambientes/abrir';
import type { Cuadro, EscenaAmbiente } from './ambientes/contrato';
import { DE_ROPA, DE_SITIO, Transicion } from './ambientes/transicion';
import type { AvatarCargado } from './avatar';
import { Figura } from './figura';
import { fotografiar } from './fotos';
import { SEPARACION, Mirador } from './mirador';
import { texturasDelModelo } from './modelos';
import type { NombreDeAdeman } from './movimiento/ademanes';
import type { Hueso } from './movimiento/huesos';
import { enCero } from './movimiento/mandos';
import { POSES, type Pose } from './movimiento/posturas';
import { SIN_MARGENES, type Medida } from './orbita';
import { Personaje } from './personaje';
import { COSTURAS, huecoEn, PUNTOS } from './puntos';

/** Dos avatares iguales no se mueven a la vez. */
const SEMILLAS = [7, 19];
const CALIDAD = { foto: 0.93, retrato: 0.86 };
/** Parte de una portada que se deja bajo los pies: la tapa el nombre del outfit. */
const SUELO = 0.09;
/** De dónde sale un cambio de sitio: de la cintura del avatar. */
const CINTURA = { hueso: 'cadera', desvio: [0, 0.05, 0] } as const;

const sitio = new Vector3();

/** Milisegundos que se espera, como mucho, a la tarjeta gráfica: pasados, se viste igual. */
const PACIENCIA = 2500;

const unFotograma = () => new Promise(requestAnimationFrame);

const modelosDe = (cargados: readonly AvatarCargado[]): Object3D[] =>
  cargados.flatMap(({ maniqui, cabeza, piezas }) => [
    maniqui,
    ...(cabeza ? [cabeza] : []),
    ...piezas.map(({ escena }) => escena),
  ]);

type EnPantalla = { x: number; y: number };

/**
 * El avatar, o dos, en su ambiente, con la cámara que los mira. No sabe nada de React ni tiene reloj
 * propio: quien lo usa dice cuándo avanza y cuándo se pinta.
 */
export class Plato {
  /** Pasa algo que merece verse con todos los fotogramas. */
  conPrisa = false;

  private parado = false;
  private readonly personajes: Personaje[] = [];
  private readonly figuras = new Group();
  private readonly transicion = new Transicion();
  private readonly oyentes = new Set<() => void>();
  private vestidos: readonly AvatarCargado[] = [];
  /** Los modelos que ya han estado en la tarjeta gráfica, y los que están yendo. */
  private readonly estrenados = new WeakSet<Object3D>();
  private enCamino: { modelos: readonly Object3D[]; listo: Promise<void> } | null = null;
  private liberado = false;
  private ambiente: EscenaAmbiente | null = null;
  /** El de las portadas, cuando no vale el que se está viendo. */
  private otro: EscenaAmbiente | null = null;
  private papel: Papel | null = null;
  private pose: Pose | null = null;
  private pintado = false;

  constructor(
    private readonly renderer: WebGLRenderer,
    private readonly escena: Scene,
    private readonly camara: PerspectiveCamera,
    readonly mirador: Mirador,
    /** Hay algo nuevo que pintar. */
    readonly alCambiar: () => void,
  ) {
    escena.add(this.figuras);
  }

  private get cuadro(): Cuadro {
    return { renderer: this.renderer, escena: this.escena, camara: this.camara };
  }

  /** Sin animaciones: los cambios son inmediatos y el avatar no se mueve. */
  get quieto() {
    return this.parado;
  }

  aquietar(quieto: boolean) {
    this.parado = quieto;
  }

  /** Lo nuevo se abre paso desde un punto del cuerpo. */
  private disimular(apertura: typeof DE_SITIO, { hueso, desvio } = CINTURA as Donde) {
    if (this.quieto || !this.pintado) return;
    const desde = new Vector2(0.5, 0.5);
    if (this.personajes.length === 1) {
      this.personajes[0].situar(hueso, desvio, sitio).project(this.camara);
      desde.set(sitio.x / 2 + 0.5, sitio.y / 2 + 0.5);
    }
    this.transicion.congelar(this.cuadro, desde, apertura);
  }

  /**
   * Lleva a la tarjeta gráfica lo que todavía no se ha visto. De una vez, pararía la imagen medio
   * segundo: va a trozos, y mientras el avatar sigue moviéndose con lo que llevaba.
   */
  estrenar(cargados: readonly AvatarCargado[]): Promise<void> {
    const nuevos = modelosDe(cargados).filter((modelo) => !this.estrenados.has(modelo));
    const { enCamino } = this;
    // Al abrir la app no hay nada que seguir viendo.
    if (nuevos.length === 0 || !this.pintado) return Promise.resolve();
    if (enCamino && nuevos.every((modelo) => enCamino.modelos.includes(modelo))) return enCamino.listo;
    const listo = this.llevar(cargados, nuevos);
    this.enCamino = { modelos: nuevos, listo };
    return listo;
  }

  private async llevar(cargados: readonly AvatarCargado[], nuevos: readonly Object3D[]) {
    const { renderer } = this;
    const figuras = cargados.map((cargado) => new Figura(cargado));
    const grupo = new Group().add(...figuras.map((figura) => figura.grupo));
    const programas = renderer.compileAsync(grupo, this.camara, this.escena);
    for (const textura of nuevos.flatMap((modelo) => [...texturasDelModelo(modelo)])) {
      await unFotograma();
      if (this.liberado) break;
      renderer.initTexture(textura);
    }
    await Promise.race([programas, new Promise((seguir) => setTimeout(seguir, PACIENCIA))]);
    for (const figura of figuras) figura.liberar();
    for (const modelo of nuevos) this.estrenados.add(modelo);
  }

  /** Cambia de ropa en cuanto se puede ver la nueva, si `senal` no se ha anulado antes. */
  async vestir(cargados: readonly AvatarCargado[], senal: AbortSignal) {
    if (!this.quieto) await this.estrenar(cargados);
    if (!senal.aborted && !this.liberado) this.cambiarDeRopa(cargados);
  }

  private cambiarDeRopa(cargados: readonly AvatarCargado[]) {
    const { personajes, vestidos: antes, mirador } = this;
    const sonLosMismos = cargados.length === antes.length;
    const cambios = sonLosMismos ? cargados.map((ahora, i) => compararRopa(antes[i], ahora)) : [];
    const cambio = cambios.find((hueco) => hueco !== null)?.hueco;
    if (sonLosMismos) this.disimular(DE_ROPA, cambio && PUNTOS[cambio]);
    else this.disimular(DE_SITIO);

    while (personajes.length > cargados.length) personajes.pop()!.liberar();
    cargados.forEach((cargado, i) => {
      if (!personajes[i]) {
        personajes[i] = new Personaje(SEMILLAS[i % SEMILLAS.length]);
        personajes[i].adoptar(this.pose);
        this.figuras.add(personajes[i]);
      }
      if (cargado !== antes[i]) personajes[i].vestir(cargado);
      personajes[i].position.x = cargados.length > 1 ? (i - 0.5) * SEPARACION : 0;
      const nuevo = cambios[i];
      if (nuevo?.anadido) personajes[i].pedir(PUNTOS[nuevo.hueco].reaccion);
    });
    mirador.enmarcar(cargados.length);
    this.vestidos = cargados;
    for (const modelo of modelosDe(cargados)) this.estrenados.add(modelo);
    this.colocar(0);
    this.ambiente?.ponerFiguras(this.figuras);
    this.alCambiar();
  }

  /** Si ya se ve con ese artículo puesto. */
  lleva(id: string): boolean {
    return this.vestidos.some(({ piezas }) => piezas.some((pieza) => pieza.id === id));
  }

  /** Cambia de ambiente cuando el nuevo está listo; mientras, se sigue viendo el que hay. */
  async poner(id: string, senal: AbortSignal) {
    if (this.ambiente?.id === id) return;
    const nuevo = await abrirAmbiente(id, this.renderer, senal);
    if (senal.aborted) {
      nuevo.liberar();
      return;
    }
    if (this.papel) nuevo.tenir(this.papel);
    this.disimular(DE_SITIO);
    this.ambiente?.liberar();
    nuevo.montar(this.escena);
    nuevo.ponerFiguras(this.figuras);
    this.ambiente = nuevo;
    this.alCambiar();
  }

  tenir(papel: Papel) {
    this.papel = papel;
    this.ambiente?.tenir(papel);
    this.alCambiar();
  }

  /** También los que lleguen después: al volver a montar el lienzo, todavía no hay ninguno. */
  adoptar(pose: Pose | null) {
    this.pose = pose;
    for (const personaje of this.personajes) personaje.adoptar(pose);
    this.alCambiar();
  }

  pedir(ademan: NombreDeAdeman, cual = 0) {
    this.personajes[cual]?.pedir(ademan);
    this.alCambiar();
  }

  /** Acerca la cámara a un hueco; con `null`, enseña el avatar entero. */
  mirar(hueco: Hueco | null) {
    this.mirador.mirar(hueco && PUNTOS[hueco].zona);
    this.alCambiar();
  }

  /** De frente y entero, como al principio. */
  volver() {
    this.mirador.volver();
    this.alCambiar();
  }

  private colocar(segundos: number) {
    this.mirador.colocar(this.camara);
    for (const personaje of this.personajes) {
      personaje.rotation.y = this.mirador.giroDeLosAvatares;
      personaje.avanzar(segundos, this.camara.position, this.quieto);
    }
  }

  /** Avanza un fotograma. Devuelve si hace falta otro. */
  avanzar(segundos: number): boolean {
    const { quieto, ambiente } = this;
    const viaja = this.mirador.avanzar(segundos, quieto);
    this.colocar(segundos);
    const sopla = ambiente?.avanzar(segundos, quieto) ?? false;
    const cambia = this.transicion.avanzar(segundos, quieto);
    this.conPrisa = viaja || cambia || (!quieto && this.personajes.some(({ ocupado }) => ocupado));
    return this.conPrisa || sopla || !quieto;
  }

  /** Devuelve si ya había algo que enseñar. */
  pintar(): boolean {
    if (!this.ambiente || !this.personajes.length) return false;
    this.ambiente.preparar(this.cuadro);
    this.renderer.render(this.escena, this.camara);
    // La primera transición ya encontrará su programa hecho.
    if (!this.pintado) this.renderer.compileAsync(this.transicion, this.camara, this.escena);
    this.pintado = true;
    for (const avisar of this.oyentes) avisar();
    return true;
  }

  /** Avisa después de pintar cada fotograma. Devuelve cómo dejar de hacerlo. */
  escuchar(alPintar: () => void): () => void {
    this.oyentes.add(alPintar);
    this.alCambiar();
    return () => {
      this.oyentes.delete(alPintar);
    };
  }

  private proyectar(punto: Vector3): EnPantalla {
    const { x, y } = punto.project(this.camara);
    const { ancho, alto } = this.mirador.medida;
    return { x: ((x + 1) / 2) * ancho, y: ((1 - y) / 2) * alto };
  }

  /** Dónde queda en la pantalla el sitio de un hueco. */
  situar(hueco: Hueco, cual = 0): EnPantalla | null {
    const personaje = this.personajes[cual];
    if (!personaje) return null;
    const { hueso, desvio } = PUNTOS[hueco];
    return this.proyectar(personaje.situar(hueso, desvio, sitio));
  }

  /** Dónde se cose la etiqueta de un hueco, en la pantalla: a la izquierda y a la derecha de quien mira. */
  costuras(hueco: Hueco): [EnPantalla, EnPantalla] | null {
    const [personaje] = this.personajes;
    if (!personaje) return null;
    const { huesos, desvio: [x, y, z] } = COSTURAS[hueco];
    const [a, b] = huesos.map((hueso, lado) =>
      this.proyectar(personaje.situar(hueso, [lado ? -x : x, y, z], sitio)),
    );
    return a.x < b.x ? [a, b] : [b, a];
  }

  /** Lo que mide en la pantalla un metro del avatar, en píxeles. */
  metro(cual = 0): number {
    const [a, b] = (['cadera', 'cabeza'] as const).map((hueso) =>
      this.personajes[cual].situar(hueso, [0, 0, 0], new Vector3()),
    );
    const metros = a.distanceTo(b);
    const [p, q] = [this.proyectar(a), this.proyectar(b)];
    return Math.hypot(p.x - q.x, p.y - q.y) / metros;
  }

  /** Qué avatar y qué parte de él hay en un punto de la pantalla. */
  tocado(punto: EnPantalla): { cual: number; hueco: Hueco } | null {
    for (const [cual, personaje] of this.personajes.entries()) {
      const enPantalla = (hueso: Hueso) =>
        this.proyectar(personaje.situar(hueso, [0, 0, 0], sitio));
      const hueco = huecoEn(punto, enPantalla, this.metro(cual));
      if (hueco) return { cual, hueco };
    }
    return null;
  }

  /** Lo que se ve, sin la interfaz y con otra forma. */
  fotografiar(medida: Medida): Promise<Blob> {
    const { renderer, escena, ambiente, transicion } = this;
    if (!ambiente) return Promise.reject(new Error('Todavía no hay nada que fotografiar'));
    const camara = new PerspectiveCamera();
    this.mirador.colocarParaFoto(camara, medida);
    for (const personaje of this.personajes) personaje.abrirLosOjos();
    const { visible } = transicion;
    transicion.visible = false;
    const foto = fotografiar({ renderer, escena, camara, ambiente }, medida, CALIDAD.foto);
    transicion.visible = visible;
    this.alCambiar();
    return foto;
  }

  /**
   * Un avatar en su pose natural y visto siempre igual, para la portada de un outfit. No toca lo que
   * se ve. Al acabar con todos hay que llamar a `terminarRetratos`.
   */
  async retratar(
    cargado: AvatarCargado,
    { ambiente: id, papel, medida }: { ambiente: string; papel: Papel; medida: Medida },
  ): Promise<Blob> {
    await this.estrenar([cargado]);
    let prestado = this.ambiente?.id === id;
    if (!prestado && this.otro?.id !== id) {
      this.terminarRetratos();
      this.otro = await abrirAmbiente(id, this.renderer);
      // Mientras se abría, puede haberse puesto ese mismo.
      prestado = this.ambiente?.id === id;
    }
    const ambiente = (prestado ? this.ambiente : this.otro)!;

    const figura = new Figura(cargado);
    figura.posar({ ...enCero(), ...POSES.natural });
    const escena = new Scene();
    escena.add(figura.grupo);
    const camara = new PerspectiveCamera();
    new Mirador().colocarParaFoto(camara, medida, { ...SIN_MARGENES, abajo: medida.alto * SUELO });
    ambiente.desmontar();
    ambiente.montar(escena);
    ambiente.ponerFiguras(figura.grupo);
    this.igualarPapel(ambiente, papel);
    const { renderer } = this;
    const foto = fotografiar({ renderer, escena, camara, ambiente }, medida, CALIDAD.retrato);
    ambiente.desmontar();
    figura.liberar();
    if (prestado) {
      ambiente.montar(this.escena);
      ambiente.ponerFiguras(this.figuras);
      if (this.papel) this.igualarPapel(ambiente, this.papel);
      this.alCambiar();
    }
    return foto;
  }

  private igualarPapel(ambiente: EscenaAmbiente, papel: Papel) {
    ambiente.tenir(papel);
    ambiente.avanzar(0, true);
  }

  terminarRetratos() {
    this.otro?.liberar();
    this.otro = null;
  }

  liberar() {
    this.liberado = true;
    this.terminarRetratos();
    this.transicion.liberar();
    this.ambiente?.liberar();
    this.ambiente = null;
    for (const personaje of this.personajes.splice(0)) personaje.liberar();
    this.figuras.removeFromParent();
    this.oyentes.clear();
  }
}

type Donde = { hueso: Hueso; desvio: readonly [number, number, number] };

/** El primer hueco en el que algo ha cambiado, y si se ha puesto o se ha quitado. */
function compararRopa(antes: AvatarCargado, ahora: AvatarCargado) {
  const [viejas, nuevas] = [antes, ahora].map(({ piezas }) => new Set(piezas.map(({ id }) => id)));
  const anadida = ahora.piezas.find(({ id }) => !viejas.has(id));
  if (anadida) return { hueco: anadida.hueco, anadido: true };
  const quitada = antes.piezas.find(({ id }) => !nuevas.has(id));
  return quitada ? { hueco: quitada.hueco, anadido: false } : null;
}
