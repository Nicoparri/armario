import { Box3, Vector3, type Object3D, type Scene, type Texture, type WebGLRenderer } from 'three';

import type { Papel } from '@/theme/papel';
import type { Aire } from './aire';
import type { Contacto } from './contacto';
import type { Cuadro, EscenaAmbiente } from './contrato';
import { GIRO_DEL_ENTORNO, type Entorno } from './entorno';
import type { Focos } from './focos';
import { azimutDe } from './optica';
import { medirImagen } from './pases';
import type { Reflejo } from './reflejo';
import { articulacionesDe, medirSilueta, Vigia } from './silueta';
import type { Telon } from './telon';

export type Piezas = {
  telon: Telon;
  focos: Focos;
  contacto: Contacto;
  reflejo: Reflejo | null;
  aire: Aire[];
  entorno: Entorno;
  intensidadDelEntorno: number;
  /** Las que hay que liberar con el sitio. */
  texturas: Texture[];
  /** Lo que solo tiene ese sitio y va también en la escena. */
  extras?: (Object3D & { liberar(): void })[];
};

/** Lo que comparten todos los ambientes: cuándo y en qué orden se prepara cada pieza. */
export class Sitio implements EscenaAmbiente {
  private escena: Scene | null = null;
  protected figuras: Object3D | null = null;
  private giro = 0;
  private cambiada = true;
  private readonly vigia = new Vigia(5e-4);

  constructor(
    readonly id: string,
    protected readonly renderer: WebGLRenderer,
    protected readonly piezas: Piezas,
  ) {
    // El mapa de sombras se pinta al empezar cada `render`: ahora ya existe y se puede leer.
    piezas.telon.onBeforeRender = () => piezas.focos.enlazarMapa();
  }

  private get objetos(): Object3D[] {
    const { focos, telon, aire, extras = [] } = this.piezas;
    return [focos, telon, ...aire, ...extras];
  }

  montar(escena: Scene) {
    this.escena = escena;
    escena.add(...this.objetos);
    escena.environment = this.piezas.entorno.textura;
    escena.environmentIntensity = this.piezas.intensidadDelEntorno;
  }

  desmontar() {
    const { escena } = this;
    if (!escena) return;
    escena.remove(...this.objetos);
    // Si ya se ha montado otro sitio, el entorno es el suyo.
    if (escena.environment === this.piezas.entorno.textura) escena.environment = null;
    this.escena = null;
  }

  ponerFiguras(figuras: Object3D | null) {
    const { focos, contacto, aire } = this.piezas;
    this.figuras = figuras;
    const caja = figuras ? medirSilueta(figuras) : new Box3();
    this.vigia.vigilar(figuras ? articulacionesDe(figuras) : []);
    focos.encuadrar(caja);
    contacto.poner(figuras, caja);
    for (const capa of aire) capa.encuadrar(caja);
    this.cambiada = true;
  }

  tenir(_papel: Papel) {
    // Solo el estudio cambia de color.
  }

  girar(angulo: number) {
    this.giro = angulo;
  }

  avanzar(segundos: number, quieto: boolean): boolean {
    if (!this.piezas.aire.length || quieto) return false;
    for (const aire of this.piezas.aire) aire.avanzar(segundos);
    return true;
  }

  /** Cuánto se giran las luces y el fondo cuando se mira desde `azimut`. */
  protected orientar(_azimut: number) {
    return { luces: this.giro, fondo: this.giro };
  }

  preparar(cuadro: Cuadro) {
    const { renderer, escena, camara } = cuadro;
    const { telon, focos, contacto, aire } = this.piezas;
    camara.updateMatrixWorld();
    escena.updateMatrixWorld();
    const azimut = azimutDe(camara);
    const giro = this.orientar(azimut);

    const movida = this.vigia.seHaMovido() || this.cambiada;
    this.cambiada = false;
    focos.orientar(azimut, giro.luces, movida);
    contacto.actualizar(renderer);
    escena.environmentRotation.set(0, giro.luces + GIRO_DEL_ENTORNO, 0);
    telon.apuntar(camara, giro.fondo);
    const { y: alto } = medirImagen(renderer);
    for (const capa of aire) capa.apuntar(camara, giro.fondo, alto);
    this.pintarPases(cuadro);
  }

  /** Lo que hay que tener pintado antes que la imagen. */
  protected pintarPases(cuadro: Cuadro) {
    if (this.piezas.reflejo && veElSuelo(cuadro)) this.reflejar(cuadro);
  }

  /** Pinta la escena de verdad, y con ella el mapa de sombras: después ya no hay que repetirlo. */
  protected reflejar(cuadro: Cuadro) {
    if (this.figuras) this.piezas.reflejo?.pintar(cuadro, this.figuras, this.piezas.focos);
  }

  liberar() {
    this.desmontar();
    const { telon, focos, contacto, reflejo, aire, entorno, texturas, extras = [] } = this.piezas;
    const piezas = [telon, focos, contacto, reflejo, entorno, ...aire, ...extras];
    for (const pieza of piezas) pieza?.liberar();
    for (const textura of texturas) textura.dispose();
  }
}

/** De cerca, el suelo queda fuera de la imagen y no hace falta pintar el reflejo. */
function veElSuelo({ camara }: Cuadro): boolean {
  const abajo = new Vector3(0, -1, 0.5).unproject(camara).sub(camara.position).normalize();
  if (abajo.y >= 0) return false;
  const pisa = abajo.multiplyScalar(-camara.position.y / abajo.y).add(camara.position);
  // Solo se refleja lo que queda entre la cámara y el avatar.
  return pisa.x * camara.position.x + pisa.z * camara.position.z > 0;
}
