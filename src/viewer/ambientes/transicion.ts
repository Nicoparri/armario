import {
  FramebufferTexture,
  Mesh,
  ShaderMaterial,
  Vector2,
  type BufferGeometry,
  type Texture,
} from 'three';

import type { Cuadro } from './contrato';
import { crearPantalla } from './pases';

/** Cómo se abre paso lo nuevo. Las medidas, en alturas de la imagen. */
type Apertura = {
  segundos: number;
  /** Lo que mide el borde entre lo nuevo y lo viejo. */
  borde: number;
  /** Lo que se resisten a irse las luces de lo viejo. */
  luces: number;
  /** Con menos de 1 se abre a lo alto, para que el avatar cambie de una vez. */
  aplaste: number;
};

export const DE_SITIO: Apertura = { segundos: 0.7, borde: 0.42, luces: 0.24, aplaste: 0.72 };
export const DE_ROPA: Apertura = { segundos: 0.42, borde: 0.3, luces: 0, aplaste: 1 };

/**
 * Cambio de un ambiente o de una prenda. Guarda la última imagen y la va abriendo desde un punto
 * hacia fuera, como si lo nuevo se extendiera a partir de él. No mueve ni un píxel: el avatar sigue
 * en su sitio.
 */
export class Transicion extends Mesh<BufferGeometry, ShaderMaterial> {
  private copia: Texture | null = null;
  private apertura = DE_SITIO;
  private avance = 1;

  constructor() {
    super(
      crearPantalla(),
      new ShaderMaterial({
        transparent: true,
        depthTest: false,
        depthWrite: false,
        // La copia ya viene como se vio: no hay que volver a pasarla por la curva de la escena.
        toneMapped: false,
        uniforms: {
          copia: { value: null },
          desde: { value: new Vector2() },
          escala: { value: new Vector2(1, 1) },
          frente: { value: 0 },
          borde: { value: 0 },
          luces: { value: 0 },
        },
        vertexShader: /* glsl */ `
          varying vec2 pantalla;
          void main() {
            pantalla = position.xy * 0.5 + 0.5;
            gl_Position = vec4(position.xy, 0.0, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          varying vec2 pantalla;
          uniform sampler2D copia;
          uniform vec2 desde;
          uniform vec2 escala;
          uniform float frente;
          uniform float borde;
          uniform float luces;
          void main() {
            vec3 color = texture2D(copia, pantalla).rgb;
            // Las luces son lo último que se apaga: el borde sigue lo que hay en la imagen y no se
            // ve abrirse un círculo.
            float lejos = length((pantalla - desde) * escala)
              + luces * dot(color, vec3(0.2126, 0.7152, 0.0722));
            float queda = smoothstep(frente - borde, frente, lejos);
            if (queda <= 0.0) discard;
            gl_FragColor = vec4(color, queda);
          }`,
      }),
    );
    this.frustumCulled = false;
    this.renderOrder = 2000;
    this.visible = false;
  }

  /**
   * Guarda lo que se ve ahora mismo, incluida otra transición a medias. Después de llamarla ya se
   * puede cambiar la escena. `desde`, de 0 a 1 y con el origen abajo a la izquierda. No toca
   * `preparar`: vale lo del último fotograma.
   */
  congelar({ renderer, escena, camara }: Cuadro, desde: Vector2, apertura = DE_SITIO) {
    const { x: ancho, y: alto } = renderer.getDrawingBufferSize(new Vector2());
    const copia = new FramebufferTexture(ancho, alto);
    // El navegador puede haber borrado ya el lienzo: se vuelve a pintar justo antes de copiarlo.
    renderer.render(escena, camara);
    renderer.copyFramebufferToTexture(copia);
    // Si se cambia de ropa mientras cambia el sitio, termina el cambio grande.
    if (this.avance < 1 && this.apertura === DE_SITIO) apertura = DE_SITIO;
    this.soltar();
    this.copia = copia;
    this.apertura = apertura;
    this.avance = 0;
    const { uniforms } = this.material;
    uniforms.copia.value = copia;
    uniforms.desde.value.copy(desde);
    uniforms.escala.value.set(ancho / alto, apertura.aplaste);
    uniforms.borde.value = apertura.borde;
    uniforms.luces.value = apertura.luces;
    uniforms.frente.value = 0;
    this.visible = true;
    escena.add(this);
  }

  /** Devuelve si aún no ha terminado. Con `quieto`, el cambio es inmediato. */
  avanzar(segundos: number, quieto: boolean): boolean {
    if (!this.copia) return false;
    const { apertura, material } = this;
    this.avance = quieto ? 1 : this.avance + segundos / apertura.segundos;
    if (this.avance >= 1) {
      this.soltar();
      return false;
    }
    const { frente, escala, desde } = material.uniforms;
    const { x, y } = desde.value;
    const esquina = Math.hypot(
      Math.max(x, 1 - x) * escala.value.x,
      Math.max(y, 1 - y) * escala.value.y,
    );
    // Responde en el acto y acaba despacio.
    const recorrido = esquina + apertura.luces + apertura.borde;
    frente.value = (1 - (1 - this.avance) ** 2) * recorrido;
    return true;
  }

  private soltar() {
    this.copia?.dispose();
    this.copia = null;
    this.avance = 1;
    this.material.uniforms.copia.value = null;
    this.visible = false;
    this.removeFromParent();
  }

  liberar() {
    this.soltar();
    this.geometry.dispose();
    this.material.dispose();
  }
}
