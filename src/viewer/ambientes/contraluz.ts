import {
  AdditiveBlending,
  Box3,
  Color,
  Data3DTexture,
  DepthTexture,
  GreaterDepth,
  HalfFloatType,
  LessEqualCompare,
  LinearFilter,
  Matrix4,
  Mesh,
  OrthographicCamera,
  RedFormat,
  RepeatWrapping,
  ShaderMaterial,
  Vector2,
  Vector3,
  WebGLRenderTarget,
  type Object3D,
  type WebGLRenderer,
} from 'three';

import { Aire } from './aire';
import { CONTACTO, Contacto } from './contacto';
import type { Cuadro } from './contrato';
import { calcularPanorama, Entorno } from './entorno';
import { encuadrarSombra, Focos, SOMBRA } from './focos';
import { LEER_SUAVE, RUIDO } from './glsl';
import {
  ajustar,
  crearPantalla,
  EscenaPrestada,
  medirImagen,
  Pase,
  pintarEn,
  VERTICE_DE_FIGURA,
} from './pases';
import { medirSilueta } from './silueta';
import type { Terna } from './proyeccion';
import { REFLEJO, Reflejo } from './reflejo';
import { Sitio } from './sitio';
import { Telon } from './telon';

/** Dos focos por detrás y por encima, fuera de la imagen. X a la derecha y Z hacia la cámara. */
const FOCOS = [
  { lampara: new Vector3(-2.2, 4.7, -2.6), apunta: new Vector3(0.12, 0.75, 0.05) },
  { lampara: new Vector3(2.0, 4.9, -3.2), apunta: new Vector3(-0.12, 0.7, 0.0) },
];
/** Algo frío por la izquierda y algo cálido por la derecha: el contorno se dibuja en dos tonos. */
const COLORES: Terna[] = [
  [0.88, 0.97, 1.09],
  [1.07, 0.97, 0.86],
];
/** Tangente de la mitad de su abertura. */
const ABERTURA = 0.115;

const vec3 = ({ x, y, z }: Vector3) => `vec3(${[x, y, z].map((n) => n.toFixed(5)).join(', ')})`;
const EJES = FOCOS.map(({ lampara, apunta }) => apunta.clone().sub(lampara).normalize());

/** La luz de cada foco en un punto, en los ejes de los focos. */
const HACES = /* glsl */ `
  const vec3 LAMPARA_A = ${vec3(FOCOS[0].lampara)};
  const vec3 LAMPARA_B = ${vec3(FOCOS[1].lampara)};
  const vec3 EJE_A = ${vec3(EJES[0])};
  const vec3 EJE_B = ${vec3(EJES[1])};
  const float ABERTURA = ${ABERTURA};
  float haz(vec3 punto, vec3 lampara, vec3 eje) {
    vec3 v = punto - lampara;
    float h = dot(v, eje);
    if (h < 0.2) return 0.0;
    float r = length(v - eje * h) / (h * ABERTURA);
    // 1 a la altura del avatar; más fuerte cuanto más cerca de la lámpara.
    return (1.0 - smoothstep(0.7, 1.0, r)) * (0.75 + 0.5 * exp(-3.0 * r * r)) * 27.0 / (h * h);
  }`;

/** El polvo solo se ve dentro de los focos. */
const HACES_EN_EL_POLVO = /* glsl */ `
  uniform vec3 colorA;
  uniform vec3 colorB;
  ${HACES}
  vec3 alumbrar(vec3 p) {
    return colorA * haz(p, LAMPARA_A, EJE_A) + colorB * haz(p, LAMPARA_B, EJE_B);
  }`;

const NIEBLA = /* glsl */ `
  #include <common>
  varying vec2 lugar;
  uniform vec4 objetivo;
  uniform mat3 ojoASitio;
  uniform mat3 sitioAMundo;
  uniform vec3 origen;
  uniform float tiempo;
  uniform float brillo;
  uniform float rugosidad;
  uniform sampler2DShadow mapaDeSombra;
  uniform mat4 aSombra;
  uniform sampler2DShadow mapaDelOtro;
  uniform mat4 aSombraDelOtro;
  uniform highp sampler3D nubes;
  ${RUIDO}
  ${HACES}

  float tapar(sampler2DShadow mapa, vec3 p) {
    if (any(greaterThan(abs(p.xy - 0.5), vec2(0.5)))) return 1.0;
    return textureLod(mapa, vec3(p.xy, min(p.z, 1.0) - 0.004), 0.0);
  }

  /** Lo espeso que está el humo, en jirones que suben despacio. 1 de media. */
  float humo(vec3 p) {
    vec3 q = p * vec3(0.32, 0.24, 0.32) + vec3(0.02, -0.03, 0.01) * tiempo;
    float n = 0.62 * textureLod(nubes, q, 0.0).r + 0.38 * textureLod(nubes, q * 2.7 + 0.31, 0.0).r;
    return 0.3 + 2.6 * n * n;
  }

  /** Tramo del rayo que queda dentro de un cono: de \`x\` a \`y\`. */
  vec2 cruzar(vec3 o, vec3 d, vec3 lampara, vec3 eje, float fin) {
    vec3 v = o - lampara;
    float c2 = 1.0 / (1.0 + ABERTURA * ABERTURA);
    float de = dot(d, eje), ve = dot(v, eje);
    float a = de * de - c2, b = de * ve - c2 * dot(d, v), c = ve * ve - c2 * dot(v, v);
    float raiz = b * b - a * c;
    if (raiz <= 0.0) return vec2(0.0);
    raiz = sqrt(raiz);
    float t1 = (-b - raiz) / a, t2 = (-b + raiz) / a;
    vec2 tramo = vec2(min(t1, t2), max(t1, t2));
    // Con el rayo casi a lo largo del foco, uno de los dos cortes cae en el cono de detrás.
    if (a > 0.0) tramo = ve + de * tramo.x > 0.0 ? vec2(0.0, tramo.x) : vec2(tramo.y, fin);
    return clamp(tramo, 0.0, fin);
  }

  /** Luz que el polvo desvía hacia la cámara: toda y la parte que queda por delante del avatar. */
  vec2 atravesar(vec3 o, vec3 d, float fin, vec3 lampara, vec3 eje, bool otro, float azar) {
    vec2 tramo = cruzar(o, d, lampara, eje, fin);
    float largo = tramo.y - tramo.x;
    if (largo <= 0.0) return vec2(0.0);
    const int PASOS = 20;
    float paso = largo / float(PASOS);
    vec2 suma = vec2(0.0);
    for (int i = 0; i < PASOS; i++) {
      vec3 p = o + d * (tramo.x + (float(i) + azar) * paso);
      vec4 enMundo = vec4(sitioAMundo * p, 1.0);
      float luz = haz(p, lampara, eje);
      luz *= otro ? tapar(mapaDelOtro, (aSombraDelOtro * enMundo).xyz) : tapar(mapaDeSombra, (aSombra * enMundo).xyz);
      luz *= humo(p);
      suma += luz * vec2(1.0, smoothstep(-0.1, 0.25, p.z));
    }
    // El polvo empuja la luz hacia delante: brilla más cuanto más de cara viene.
    float deCara = dot(eje, -d);
    float fase = 0.35 + 0.9 * pow(0.5 + 0.5 * deCara, 3.0);
    return suma * paso * fase * 0.1;
  }

  void main() {
    vec2 imagen = lugar * 2.0 - 1.0;
    vec3 d = normalize(ojoASitio * vec3(imagen * objetivo.xy + objetivo.zw, -1.0));
    float azar = ruidoDePixel();
    float fin = d.y < 0.0 ? min(-origen.y / d.y, 12.0) : 12.0;
    vec2 a = atravesar(origen, d, fin, LAMPARA_A, EJE_A, false, azar);
    vec2 b = atravesar(origen, d, fin, LAMPARA_B, EJE_B, true, azar);
    if (d.y < 0.0 && fin < 12.0) {
      // Los focos, otra vez, en el suelo pulido.
      vec3 pie = origen + d * fin;
      vec3 r = vec3(d.x, -d.y, d.z);
      float espejo = brillo + (1.0 - brillo) * pow(1.0 + d.y, 5.0) * (1.0 - 1.5 * rugosidad);
      // A lo lejos se pierde en el humo: si no, el horizonte se vería como una raya.
      espejo *= smoothstep(11.0, 4.0, fin);
      a.x += espejo * atravesar(pie, r, 12.0, LAMPARA_A, EJE_A, false, azar).x;
      b.x += espejo * atravesar(pie, r, 12.0, LAMPARA_B, EJE_B, true, azar).x;
    }
    gl_FragColor = vec4(a.x, b.x, a.y, b.y);
  }`;

const PINTAR = /* glsl */ `
  ${HACES}
  ${LEER_SUAVE}
  ${CONTACTO}
  ${SOMBRA}
  ${REFLEJO}
  uniform sampler2D niebla;
  uniform vec3 colorA;
  uniform vec3 colorB;
  uniform sampler2DShadow mapaDelOtro;
  uniform mat4 aSombraDelOtro;
  uniform vec2 porMetroDelOtro;

  vec3 pintar(vec3 d) {
    vec4 haces = leerSuave(niebla, pantalla, 0.0);
    // Negro, pero no vacío: algo de neblina se ve hasta donde no llegan los focos.
    float altura = d.y * 2.2 + 0.1;
    vec3 aire = vec3(0.0060, 0.0076, 0.0108) * (0.35 + exp(-altura * altura * 4.0) * 1.5);
    vec3 luz = aire + colorA * haces.x + colorB * haces.y;
    if (d.y >= 0.0) return luz;

    float distancia = -origen.y / d.y;
    vec3 punto = origen + d * distancia;
    vec3 enMundo = sitioAMundo * punto;
    float lejos = length(punto.xz);
    luz -= aire * smoothstep(9.0, 2.0, distancia) * 0.75;

    // Los círculos de luz en el suelo, con la sombra larga del avatar hacia la cámara.
    float a = haz(punto, LAMPARA_A, EJE_A) * iluminar(enMundo);
    vec2 abre = (0.004 + 0.02 * max(0.0, lejos - 0.2)) * porMetroDelOtro;
    float b = haz(punto, LAMPARA_B, EJE_B) * filtrarSombra(mapaDelOtro, (aSombraDelOtro * vec4(enMundo, 1.0)).xyz, abre);
    vec3 suelo = (colorA * a + colorB * b + 0.1) * 0.042;
    // A lo lejos se pierde en el humo, para que no se vea dónde acaba.
    suelo *= (1.0 - ocluir(enMundo.xz)) * smoothstep(11.0, 4.0, distancia);
    vec4 figura = leerReflejo(enMundo, sitioAMundo * d, distancia);
    return luz + suelo + reflejar(-d.y) * figura.a * figura.rgb;
  }`;

/** Humo de un plató: ruido suave que se repite, para que los focos no parezcan de plástico. */
function crearNubes(): Data3DTexture {
  const lado = 24;
  const datos = new Uint8Array(lado ** 3);
  const onda = (x: number, y: number, z: number, n: number, fase: number) =>
    Math.sin(((x * n + fase) * 2 * Math.PI) / lado + 2 * Math.cos((y * n * 2 * Math.PI) / lado)) *
    Math.cos(((z * n - fase) * 2 * Math.PI) / lado + 1.5 * Math.sin((x * n * 2 * Math.PI) / lado));
  for (let i = 0; i < datos.length; i++) {
    const [x, y, z] = [i % lado, Math.floor(i / lado) % lado, Math.floor(i / lado ** 2)];
    const suma =
      onda(x, y, z, 1, 3) + 0.6 * onda(y, z, x, 2, 7) + 0.4 * onda(z, x, y, 3, 1) + 0.25 * onda(x, z, y, 5, 5);
    datos[i] = Math.round(255 * Math.min(1, Math.max(0, 0.5 + suma * 0.32)));
  }
  const nubes = new Data3DTexture(datos, lado, lado, lado);
  nubes.format = RedFormat;
  nubes.minFilter = nubes.magFilter = LinearFilter;
  nubes.wrapS = nubes.wrapT = nubes.wrapR = RepeatWrapping;
  nubes.unpackAlignment = 1;
  nubes.needsUpdate = true;
  return nubes;
}

/** La sombra del segundo foco. three solo hace la del principal: dos cambiarían los materiales. */
class SombraDelOtro {
  readonly uniformes;
  private readonly destino = new WebGLRenderTarget(512, 512);
  private readonly camara = new OrthographicCamera();
  private readonly material = new ShaderMaterial({
    vertexShader: VERTICE_DE_FIGURA,
    fragmentShader: 'void main() { gl_FragColor = vec4(1.0); }',
    colorWrite: false,
  });
  private readonly escena = new EscenaPrestada(this.material);

  constructor() {
    const mapa = new DepthTexture(512, 512);
    mapa.compareFunction = LessEqualCompare;
    mapa.minFilter = mapa.magFilter = LinearFilter;
    this.destino.depthTexture = mapa;
    this.uniformes = {
      mapaDelOtro: { value: mapa },
      aSombraDelOtro: { value: new Matrix4() },
      porMetroDelOtro: { value: new Vector2(1, 1) },
    };
  }

  pintar(renderer: WebGLRenderer, figuras: Object3D | null, caja: Box3, hacia: Vector3) {
    this.escena.prestar(figuras);
    const { aSombraDelOtro, porMetroDelOtro } = this.uniformes;
    if (!caja.isEmpty()) {
      encuadrarSombra(this.camara, caja, hacia, porMetroDelOtro.value);
      // De la imagen (−1 a 1) a la textura (0 a 1).
      aSombraDelOtro.value
        .set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1)
        .multiply(this.camara.projectionMatrix)
        .multiply(this.camara.matrixWorldInverse);
    }
    pintarEn(renderer, this.destino, this.escena, this.camara);
  }

  liberar() {
    this.destino.depthTexture?.dispose();
    this.destino.dispose();
    this.material.dispose();
  }
}

/** La niebla que queda por delante del avatar: se suma solo donde está él. */
class Velo extends Mesh<ReturnType<typeof crearPantalla>, ShaderMaterial> {
  constructor(uniforms: ShaderMaterial['uniforms']) {
    super(
      crearPantalla(),
      new ShaderMaterial({
        uniforms,
        transparent: true,
        depthWrite: false,
        // Al fondo del todo y al revés: solo pasa donde ya hay algo más cerca.
        depthFunc: GreaterDepth,
        blending: AdditiveBlending,
        vertexShader: /* glsl */ `
          varying vec2 pantalla;
          void main() {
            pantalla = position.xy * 0.5 + 0.5;
            gl_Position = vec4(position.xy, 1.0, 1.0);
          }`,
        fragmentShader: /* glsl */ `
          varying vec2 pantalla;
          uniform sampler2D niebla;
          uniform vec3 colorA;
          uniform vec3 colorB;
          ${LEER_SUAVE}
          void main() {
            vec4 haces = leerSuave(niebla, pantalla, 0.0);
            // La mitad de la que tocaría: la ropa manda.
            gl_FragColor = vec4((colorA * haces.z + colorB * haces.w) * 0.5, 1.0);
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
      }),
    );
    this.frustumCulled = false;
    this.renderOrder = 1;
  }

  liberar() {
    this.geometry.dispose();
    this.material.dispose();
  }
}

const hacia = (i: number) => EJES[i].clone().negate();

function pintarLamparas() {
  const suave = (x: number, limite: number) => {
    const t = Math.min(1, Math.max(0, (limite + 0.15 - x) / 0.3));
    return t * t * (3 - 2 * t);
  };
  const frontal = new Vector3(-0.6, 0.5, 0.75).normalize();
  const lateral = new Vector3(0.85, 0.1, 0.5).normalize();
  return calcularPanorama((d, color) => {
    color.setRGB(0.03, 0.034, 0.044);
    // Un panel cálido de lado por delante, y otro flojo que le quita dureza: que se vean la ropa y la
    // piel, que a contraluz se queda gris.
    const panel = 2.6 * suave(d.angleTo(frontal), 0.36);
    color.r += panel * 1.09;
    color.g += panel * 0.99;
    color.b += panel * 0.86;
    color.addScalar(0.25 * suave(d.angleTo(lateral), 0.45));
    [0, 1].forEach((i) => {
      const luz = 16 * suave(d.angleTo(hacia(i)), 0.1);
      const [r, g, b] = COLORES[i];
      color.r += luz * r;
      color.g += luz * g;
      color.b += luz * b;
    });
  });
}

const irradiancia = (i: number, fuerza: number) => COLORES[i].map((x) => x * fuerza) as Terna;

function crearPartes(renderer: WebGLRenderer) {
  const entorno = new Entorno(renderer, pintarLamparas());
  const focos = new Focos({
    principal: { direccion: hacia(0).toArray() as Terna, color: irradiancia(0, 9), radio: 0.02 },
    apoyos: [{ direccion: hacia(1).toArray() as Terna, color: irradiancia(1, 7.5) }],
    armonicos: entorno.armonicos,
    entorno: 1,
    minimo: 1.6,
    maximo: Infinity,
    // Los focos caen desde arriba: este, más bajo, repasa el borde de los brazos y las piernas.
    contraluz: 16,
  });
  const contacto = new Contacto();
  const reflejo = new Reflejo(0.05, 0.045);
  const otro = new SombraDelOtro();
  const nubes = crearNubes();
  const imagen = new WebGLRenderTarget(1, 1, { type: HalfFloatType, depthBuffer: false });
  const colores = {
    colorA: { value: new Color(...COLORES[0]) },
    colorB: { value: new Color(...COLORES[1]) },
  };
  const telon = new Telon({
    pintar: PINTAR,
    uniformes: {
      ...contacto.uniformes,
      ...focos.uniformes,
      ...reflejo.uniformes,
      ...otro.uniformes,
      ...colores,
      niebla: { value: imagen.texture },
    },
  });
  const niebla = new Pase({
    uniforms: {
      ...telon.material.uniforms,
      nubes: { value: nubes },
      tiempo: { value: 0 },
    },
    fragmentShader: NIEBLA,
  });
  const polvo = new Aire({
    tipo: 'polvo',
    cantidad: 900,
    tamano: 0.0016,
    zona: [4.5, 3.6, 5],
    color: [6, 6, 6],
    luz: { codigo: HACES_EN_EL_POLVO, uniformes: colores },
  });
  const velo = new Velo({ ...colores, niebla: { value: imagen.texture } });
  return { entorno, focos, contacto, reflejo, telon, otro, nubes, imagen, niebla, polvo, velo };
}

/** Plató negro con humo y dos focos de cara a la cámara, que el avatar recorta. */
export class Contraluz extends Sitio {
  private readonly caja = new Box3();

  constructor(
    renderer: WebGLRenderer,
    private readonly partes = crearPartes(renderer),
  ) {
    const { polvo, velo, nubes, ...piezas } = partes;
    super('contraluz', renderer, {
      ...piezas,
      aire: [polvo],
      extras: [velo],
      intensidadDelEntorno: 1,
      texturas: [nubes],
    });
  }

  ponerFiguras(figuras: Object3D | null) {
    super.ponerFiguras(figuras);
    this.caja.copy(figuras ? medirSilueta(figuras) : this.caja.makeEmpty());
  }

  avanzar(segundos: number, quieto: boolean): boolean {
    if (!quieto) this.partes.niebla.material.uniforms.tiempo.value += segundos;
    return super.avanzar(segundos, quieto);
  }

  /** Todo el plató acompaña a la cámara: el contraluz siempre viene de detrás. */
  protected orientar(azimut: number) {
    const { luces } = super.orientar(azimut);
    return { luces: azimut + luces, fondo: azimut + luces };
  }

  protected pintarPases(cuadro: Cuadro) {
    const { renderer } = cuadro;
    const { otro, niebla, imagen, focos, telon } = this.partes;
    const lampara = hacia(1).applyMatrix3(telon.material.uniforms.sitioAMundo.value);
    otro.pintar(renderer, this.figuras, this.caja, lampara);
    // Aunque no se vea el suelo: al pintarlo se pone al día la sombra que recorta el humo.
    this.reflejar(cuadro);
    focos.enlazarMapa();
    ajustar(imagen, medirImagen(renderer), 0.25);
    niebla.pintar(renderer, imagen);
  }

  liberar() {
    super.liberar();
    const { otro, niebla, imagen } = this.partes;
    otro.liberar();
    niebla.liberar();
    imagen.dispose();
  }
}
