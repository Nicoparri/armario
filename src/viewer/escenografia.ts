import {
  CanvasTexture,
  Color,
  Group,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  PlaneGeometry,
  ShaderMaterial,
  Vector3,
} from 'three';

import type { Papel } from '@/theme/papel';
import type { Apoyo } from './avatar';

/** El papel se pinta tal cual, sin la luz ni los tonos de la escena, para igualar al CSS. */
const aPantalla = (hex: string) => new Color(hex).convertLinearToSRGB();

/** Fondo de papel continuo: más claro detrás del avatar, con el tono de lo que lleva puesto. */
export class FondoDePapel extends Mesh<PlaneGeometry, ShaderMaterial> {
  private destino = { centro: new Color(), borde: new Color() };
  private pintado = false;

  constructor() {
    super(
      new PlaneGeometry(2, 2),
      new ShaderMaterial({
        depthTest: false,
        depthWrite: false,
        uniforms: {
          centro: { value: new Color() },
          borde: { value: new Color() },
          aspecto: { value: 1 },
        },
        vertexShader: /* glsl */ `
          varying vec2 lugar;
          void main() {
            lugar = position.xy;
            gl_Position = vec4(position.xy, 1.0, 1.0);
          }`,
        // El ruido, menor que un tono, evita las bandas del degradado.
        fragmentShader: /* glsl */ `
          varying vec2 lugar;
          uniform vec3 centro;
          uniform vec3 borde;
          uniform float aspecto;
          void main() {
            vec2 punto = vec2(lugar.x * min(aspecto, 1.5), lugar.y - 0.12);
            vec3 color = mix(centro, borde, smoothstep(0.05, 1.35, length(punto)));
            float ruido = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
            gl_FragColor = vec4(color + (ruido - 0.5) / 255.0, 1.0);
          }`,
      }),
    );
    this.frustumCulled = false;
    this.renderOrder = -1;
  }

  poner({ centro, borde }: Papel) {
    this.destino = { centro: aPantalla(centro), borde: aPantalla(borde) };
  }

  /** Avanza un fotograma del cambio de tono. Devuelve si aún no ha terminado. */
  avanzar(aspecto: number, segundos: number, sinMovimiento: boolean): boolean {
    const { uniforms } = this.material;
    uniforms.aspecto.value = aspecto;
    const avance = sinMovimiento || !this.pintado ? 1 : 1 - Math.exp(-segundos * 7);
    this.pintado = true;
    let falta = 0;
    for (const capa of ['centro', 'borde'] as const) {
      const color: Color = uniforms[capa].value;
      const destino = this.destino[capa];
      color.lerp(destino, avance);
      falta = Math.max(falta, ...color.toArray().map((x, i) => Math.abs(x - destino.toArray()[i])));
    }
    if (falta > 0.002) return true;
    uniforms.centro.value.copy(this.destino.centro);
    uniforms.borde.value.copy(this.destino.borde);
    return false;
  }
}

function crearMancha(): CanvasTexture {
  const lado = 128;
  const lienzo = document.createElement('canvas');
  lienzo.width = lienzo.height = lado;
  const dibujo = lienzo.getContext('2d')!;
  const degradado = dibujo.createRadialGradient(lado / 2, lado / 2, 0, lado / 2, lado / 2, lado / 2);
  // Caída suave, parecida a la de una sombra real.
  for (let i = 0; i <= 10; i++) {
    const radio = i / 10;
    degradado.addColorStop(radio, `rgba(0,0,0,${(1 - MathUtils.smoothstep(radio, 0, 1)) ** 1.4})`);
  }
  dibujo.fillStyle = degradado;
  dibujo.fillRect(0, 0, lado, lado);
  return new CanvasTexture(lienzo);
}

/** Sombra de contacto: una mancha bajo cada pie y otra, más tenue, bajo todo el cuerpo. */
export class SombraDeContacto extends Group {
  private readonly geometria = new PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
  private readonly mancha = crearMancha();

  private anadir(x: number, z: number, ancho: number, fondo: number, opacidad: number) {
    const material = new MeshBasicMaterial({
      map: this.mancha,
      color: '#14121a',
      transparent: true,
      opacity: opacidad,
      depthWrite: false,
      toneMapped: false,
    });
    const mancha = new Mesh(this.geometria, material);
    mancha.position.set(x, 0, z);
    mancha.scale.set(ancho, 1, fondo);
    this.add(mancha);
  }

  colocar({ suelo, pies }: Apoyo) {
    this.clear();
    // Un milímetro por debajo, para no parpadear contra la suela.
    this.position.y = suelo - 0.001;
    this.anadir(0, 0, 1.25, 0.85, 0.28);
    for (const pie of pies) {
      const centro = pie.getCenter(new Vector3());
      const medida = pie.getSize(new Vector3());
      this.anadir(centro.x, centro.z, medida.x * 2, medida.z * 1.5, 0.62);
    }
  }
}
