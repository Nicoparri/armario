import {
  BufferGeometry,
  Camera,
  Color,
  Float32BufferAttribute,
  Mesh,
  Scene,
  ShaderMaterial,
  SRGBColorSpace,
  Vector2,
  WebGLRenderTarget,
  type Object3D,
  type RenderTargetOptions,
  type ShaderMaterialParameters,
  type WebGLRenderer,
} from 'three';

/** Un solo triángulo que cubre toda la pantalla: con dos, la diagonal se calcularía dos veces. */
export function crearPantalla(): BufferGeometry {
  const geometria = new BufferGeometry();
  geometria.setAttribute('position', new Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  return geometria;
}

/**
 * Una textura en la que se pinta igual que en la pantalla, con su curva y sus colores. three solo lo
 * hace en los destinos de realidad virtual; en los demás compilaría otros sombreadores para cada
 * material del avatar. Vale también para una foto: se pone como destino antes de `preparar`.
 */
export function crearDestinoDePantalla(ancho: number, alto: number, opciones?: RenderTargetOptions) {
  const destino = new WebGLRenderTarget(ancho, alto, {
    colorSpace: SRGBColorSpace,
    // Los colores llegan ya preparados para la pantalla: que la tarjeta no los convierta otra vez.
    internalFormat: 'RGBA8',
    ...opciones,
  });
  return Object.assign(destino, { isXRRenderTarget: true });
}

/** Tamaño, en píxeles, de la imagen que se está a punto de pintar: la pantalla o una foto. */
export function medirImagen(renderer: WebGLRenderer): Vector2 {
  const destino = renderer.getRenderTarget();
  if (destino) return new Vector2(destino.width, destino.height);
  return renderer.getDrawingBufferSize(new Vector2());
}

/** Ajusta una textura a una parte de ese tamaño. Solo la rehace si ha cambiado. */
export function ajustar(destino: WebGLRenderTarget, { x, y }: Vector2, escala: number) {
  const [ancho, alto] = [x, y].map((lado) => Math.max(1, Math.ceil(lado * escala)));
  if (ancho !== destino.width || alto !== destino.height) destino.setSize(ancho, alto);
}

/** Pinta en una textura, sobre transparente, y deja el renderer como estaba. */
export function pintarEn(
  renderer: WebGLRenderer,
  destino: WebGLRenderTarget,
  escena: Scene,
  camara: Camera,
) {
  const anterior = renderer.getRenderTarget();
  const color = renderer.getClearColor(new Color());
  const opacidad = renderer.getClearAlpha();
  const { autoClear } = renderer;
  renderer.setRenderTarget(destino);
  renderer.setClearColor(0x000000, 0);
  renderer.autoClear = true;
  renderer.render(escena, camara);
  renderer.autoClear = autoClear;
  renderer.setClearColor(color, opacidad);
  renderer.setRenderTarget(anterior);
}

/**
 * Escena de paso para pintar unos objetos que están en otra, sin sacarlos de ella: solo se apuntan
 * como hijos, y sus matrices ya las ha calculado la suya.
 */
export class EscenaPrestada extends Scene {
  constructor(material: ShaderMaterial) {
    super();
    this.overrideMaterial = material;
    this.matrixWorldAutoUpdate = false;
  }

  prestar(objeto: Object3D | null) {
    this.children = objeto ? [objeto] : [];
  }
}

/** Un cálculo por cada punto de una textura. */
export class Pase {
  private readonly escena = new Scene();
  private readonly camara = new Camera();
  private readonly geometria = crearPantalla();
  readonly material: ShaderMaterial;

  constructor(parametros: ShaderMaterialParameters) {
    this.material = new ShaderMaterial({
      depthTest: false,
      depthWrite: false,
      vertexShader: /* glsl */ `
        varying vec2 lugar;
        void main() {
          lugar = position.xy * 0.5 + 0.5;
          gl_Position = vec4(position.xy, 0.0, 1.0);
        }`,
      ...parametros,
    });
    const malla = new Mesh(this.geometria, this.material);
    malla.frustumCulled = false;
    this.escena.add(malla);
  }

  pintar(renderer: WebGLRenderer, destino: WebGLRenderTarget) {
    pintarEn(renderer, destino, this.escena, this.camara);
  }

  liberar() {
    this.geometria.dispose();
    this.material.dispose();
  }
}

/** Lleva cada vértice a donde lo dejan los huesos y las muecas, como los materiales de three. */
export const VERTICE_DE_FIGURA = /* glsl */ `
  #include <common>
  #include <morphtarget_pars_vertex>
  #include <skinning_pars_vertex>
  varying vec3 punto;
  void main() {
    #include <skinbase_vertex>
    #include <begin_vertex>
    #include <morphtarget_vertex>
    #include <skinning_vertex>
    vec4 enMundo = modelMatrix * vec4(transformed, 1.0);
    punto = enMundo.xyz;
    gl_Position = projectionMatrix * viewMatrix * enMundo;
  }`;
