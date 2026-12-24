import {
  BufferGeometry,
  Color,
  CustomBlending,
  DoubleSide,
  InstancedBufferAttribute,
  InstancedBufferGeometry,
  Mesh,
  OneFactor,
  OneMinusSrcAlphaFactor,
  PlaneGeometry,
  ShaderMaterial,
  Vector2,
  Vector3,
  Vector4,
  type Box3,
  type IUniform,
  type PerspectiveCamera,
} from 'three';

import { APERTURA, DESENFOQUE, distanciaDeEnfoque } from './optica';
import type { Terna } from './proyeccion';

export type TipoDeAire =
  | 'nieve'
  | 'lluvia'
  | 'salpicaduras'
  | 'hojas'
  | 'polvo'
  | 'destellos'
  | 'vapor';

export type DatosDeAire = {
  tipo: TipoDeAire;
  cantidad: number;
  /** Radio de cada una, en metros. */
  tamano: number;
  /** Ancho, alto y fondo de la zona que ocupan alrededor del avatar. */
  zona: Terna;
  /** Luz que mandan a la cámara. En las hojas, la que reciben. */
  color: Terna;
  /** Metros por segundo, en X y Z. */
  viento?: [number, number];
  /** Segundos entre un destello y el siguiente de la misma luz. */
  ritmo?: number;
  /** Función `vec3 alumbrar(vec3 p)`: cuánta luz hay en cada punto, si no es la misma en todos. */
  luz?: { codigo: string; uniformes: Record<string, IUniform> };
};

const LUZ_IGUAL = 'vec3 alumbrar(vec3 p) { return vec3(1.0); }';

/** Números al azar, pero siempre los mismos: una foto se tiene que poder repetir. */
function crearAzar(semilla: number) {
  let estado = semilla;
  return () => {
    estado = (estado + 0x6d2b79f5) | 0;
    let t = Math.imul(estado ^ (estado >>> 15), 1 | estado);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const VERTICE = /* glsl */ `
  #include <common>
  attribute vec4 azar;
  uniform float tiempo;
  uniform float tamano;
  uniform vec3 zona;
  uniform vec2 viento;
  uniform float ritmo;
  uniform float porPixel;
  uniform vec4 figura;
  varying vec2 lugar;
  varying float fuerza;
  varying float disco;
  varying float alarga;
  varying vec4 suerte;
  varying vec3 tinte;
  ${DESENFOQUE}

  float revolver(float n) {
    return fract(sin(n * 12.9898) * 43758.5453);
  }

  /** La que sale por un lado vuelve por el otro. */
  vec3 repartir(vec3 p) {
    p = mod(p, zona);
    return vec3(p.x - zona.x * 0.5, p.y, p.z - zona.z * 0.5);
  }

  /** Se desvanecen al acercarse a los límites de la zona, para que nadie las vea aparecer. */
  float asomar(vec3 p) {
    vec3 borde = smoothstep(vec3(0.5, 1.0, 0.5), vec3(0.42, 0.88, 0.42), abs(p / zona));
    return borde.x * borde.y * borde.z;
  }

  /**
   * Las que pasan entre la cámara y el avatar se aclaran, y las desenfocadas desaparecen: en una
   * foto parecerían una mancha en la ropa. Después de \`abrir\`.
   */
  float apartar(vec3 centro, float lejos) {
    float cerca = smoothstep(0.3, 1.0, lejos);
    if (lejos > foco) return cerca;
    vec3 mundo = (modelMatrix * vec4(centro, 1.0)).xyz;
    vec3 detras = cameraPosition + (mundo - cameraPosition) * foco / lejos;
    float lado = length(detras.xz - figura.xy);
    float encima = 1.0 - smoothstep(figura.z, figura.z + 0.3, lado);
    encima *= 1.0 - smoothstep(figura.w, figura.w + 0.3, detras.y);
    return cerca * (1.0 - encima * mix(0.4, 1.0, smoothstep(0.0, 0.7, disco)));
  }

  /**
   * Radio con el que se ve algo de ese tamaño. Desenfocado ocupa más y reparte la misma luz; nunca
   * baja de un píxel, para que no parpadee.
   */
  float abrir(float radio, float lejos) {
    float borroso = 0.5 * desenfocar(lejos) * lejos;
    float visto = length(vec3(radio, borroso, 0.75 * porPixel * lejos));
    disco = borroso / visto;
    fuerza = radio / visto;
    return visto;
  }

  void descartar() {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  }

  /**
   * Un cuadrado que mira a la cámara, estirado a lo largo de \`estela\`: lo que recorre mientras el
   * objetivo está abierto.
   */
  void plantar(vec3 centro, float radio, float opacidad, vec3 estela) {
    vec4 ojo = modelViewMatrix * vec4(centro, 1.0);
    float lejos = -ojo.z;
    if (lejos < 0.3 || opacidad <= 0.0) {
      descartar();
      return;
    }
    vec2 movida = (modelViewMatrix * vec4(estela, 0.0)).xy * 0.5;
    float largo = length(movida);
    vec2 eje = normalize(movida + vec2(0.0, 1e-6));
    float visto = abrir(radio, lejos);
    ojo.xy += position.x * visto * vec2(eje.y, -eje.x) + position.y * (visto + largo) * eje;
    // No baja con el cuadrado, como tocaría, sino algo menos: si no, de cerca no se vería ninguna.
    fuerza = pow(fuerza, 1.5) * sqrt(visto / (visto + largo)) * opacidad * apartar(centro, lejos);
    alarga = largo / visto;
    lugar = position.xy;
    suerte = azar;
    tinte = alumbrar(centro);
    gl_Position = projectionMatrix * ojo;
  }`;

const FRAGMENTO = /* glsl */ `
  #include <common>
  uniform vec3 color;
  uniform float tiempo;
  varying vec2 lugar;
  varying float fuerza;
  varying float disco;
  varying float alarga;
  varying vec4 suerte;
  varying vec3 tinte;

  /** Distancia al centro, de 0 a 1, de una mota arrastrada a lo largo de su estela. */
  float medir() {
    return length(vec2(lugar.x, max(0.0, abs(lugar.y) * (1.0 + alarga) - alarga)));
  }

  /** De mota de bordes blandos a disco de borde nítido, según lo desenfocada que esté. */
  float mota(float r) {
    float nitida = exp(-3.5 * r * r) * smoothstep(1.0, 0.7, r);
    float borrosa = smoothstep(1.0, 0.88, r) * (0.7 + 0.4 * r * r);
    return mix(nitida, borrosa, disco);
  }

  /** \`cubre\`: 1 si tapa lo que hay detrás, 0 si solo suma luz. */
  void salir(vec3 luz, float opacidad, float cubre) {
    if (opacidad < 0.002) discard;
    gl_FragColor = vec4(luz, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    gl_FragColor = vec4(gl_FragColor.rgb * opacidad, opacidad * cubre);
  }`;

const cuadrado = () => new PlaneGeometry(2, 2);

type Receta = { forma: () => BufferGeometry; vertice: string; fragmento: string };

const RECETAS: Record<TipoDeAire, Receta> = {
  nieve: {
    forma: cuadrado,
    vertice: /* glsl */ `
      void main() {
        // Los grandes caen más deprisa; los pequeños, que son casi todos, los lleva el aire.
        float grande = azar.w * azar.w;
        vec3 cae = vec3(viento.x, -0.55 - 0.75 * grande, viento.y);
        vec2 ritmos = 0.6 + azar.xy;
        vec2 fases = tiempo * ritmos + azar.zx * 40.0;
        vec3 p = azar.xyz * zona + cae * tiempo;
        p.xz += 0.16 * sin(fases);
        p = repartir(p);
        cae.xz += 0.16 * ritmos * cos(fases);
        plantar(p, tamano * (0.5 + grande), asomar(p) * (0.55 + 0.45 * azar.x), cae * 0.006);
      }`,
    fragmento: /* glsl */ `
      void main() {
        // De cerca un copo no es redondo; desenfocado, es un disco sin borde.
        float angulo = atan(lugar.y, lugar.x);
        float bultos = 0.12 * sin(angulo * 2.0 + suerte.y * 40.0) + 0.09 * sin(angulo * 5.0 + suerte.z * 40.0);
        float r = medir() * (1.0 + bultos * (1.0 - disco));
        float copo = mix(exp(-2.4 * r * r), 0.8, disco) * smoothstep(1.0, 0.5, r);
        salir(color, copo * fuerza, 1.0);
      }`,
  },

  polvo: {
    forma: cuadrado,
    vertice: /* glsl */ `
      void main() {
        vec3 p = azar.xyz * zona;
        vec3 fase = azar.yzx * 50.0;
        p += 0.22 * sin(tiempo * (0.09 + 0.12 * azar.wxy) + fase);
        p.y += tiempo * (0.012 + 0.02 * azar.w);
        p.xz += viento * tiempo;
        p = repartir(p);
        // Giran sobre sí mismas y brillan a ratos.
        float brillo = 0.35 + 0.65 * pow(0.5 + 0.5 * sin(tiempo * (0.5 + azar.x) + fase.x), 3.0);
        plantar(p, tamano * (0.5 + azar.w), asomar(p) * brillo, vec3(0.0));
      }`,
    fragmento: /* glsl */ `
      void main() {
        salir(color * tinte, mota(medir()) * fuerza, 0.0);
      }`,
  },

  lluvia: {
    forma: cuadrado,
    vertice: /* glsl */ `
      void main() {
        vec3 cae = vec3(viento.x, -7.5 - 1.5 * azar.w, viento.y);
        vec3 p = repartir(azar.xyz * zona + cae * tiempo);
        // Lo que recorre una gota mientras el objetivo está abierto.
        vec4 punta = modelViewMatrix * vec4(p, 1.0);
        vec4 cola = modelViewMatrix * vec4(p - cae * 0.017, 1.0);
        float lejos = -punta.z;
        if (min(lejos, -cola.z) < 0.4) {
          descartar();
          return;
        }
        vec2 eje = normalize(cola.xy / cola.z - punta.xy / punta.z);
        vec4 ojo = mix(punta, cola, position.y * 0.5 + 0.5);
        ojo.xy += vec2(-eje.y, eje.x) * position.x * abrir(tamano, lejos);
        fuerza *= asomar(p) * apartar(p, lejos);
        lugar = position.xy;
        suerte = azar;
        gl_Position = projectionMatrix * ojo;
      }`,
    fragmento: /* glsl */ `
      void main() {
        float ancho = 1.0 - lugar.x * lugar.x;
        float largo = smoothstep(1.0, 0.2, abs(lugar.y));
        salir(color, ancho * largo * fuerza * (0.4 + 0.6 * suerte.x), 0.35);
      }`,
  },

  // De cada cuatro, una es la onda que se abre en el suelo y las otras tres, gotas que saltan.
  salpicaduras: {
    forma: cuadrado,
    vertice: /* glsl */ `
      void main() {
        float dura = 0.35 + 0.25 * azar.y;
        float vez = tiempo / dura + azar.x;
        float paso = fract(vez);
        float tirada = floor(vez) * 7.13 + azar.y * 311.7;
        float giro = revolver(tirada) * 6.2831853;
        float radio = sqrt(revolver(tirada + 1.7)) * zona.x * 0.5;
        vec3 p = vec3(cos(giro) * radio, 0.003, sin(giro) * radio);
        float borde = smoothstep(zona.x * 0.5, zona.x * 0.35, radio);
        if (azar.w < 0.25) {
          vec4 ojo = modelViewMatrix * vec4(p, 1.0);
          float abierta = tamano * 15.0 * (0.2 + 0.8 * sqrt(paso)) * (0.5 + 0.9 * azar.z);
          abrir(abierta, -ojo.z);
          p.xz += position.xy * abierta;
          fuerza = fuerza * (1.0 - paso) * (1.0 - paso) * borde * 0.6;
          disco = 2.0;
          lugar = position.xy;
          suerte = azar;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.0);
          return;
        }
        float t = paso * dura;
        float lado = azar.z * 6.2831853;
        p += vec3(cos(lado) * 0.22, 0.75 + 0.6 * azar.w, sin(lado) * 0.22) * t;
        p.y -= 4.9 * t * t;
        plantar(p, tamano, p.y > 0.0 ? borde * 0.9 : 0.0, vec3(0.0));
      }`,
    fragmento: /* glsl */ `
      void main() {
        float r = length(lugar);
        // La onda no brilla igual por todas partes: refleja lo que tiene enfrente.
        float onda = exp(-60.0 * (r - 0.8) * (r - 0.8)) + 0.4 * exp(-90.0 * (r - 0.45) * (r - 0.45));
        onda *= 0.35 + 0.65 * pow(0.5 + 0.5 * sin(atan(lugar.y, lugar.x) + suerte.z * 40.0), 2.0);
        float dibujo = disco > 1.5 ? onda : mota(medir());
        salir(color, dibujo * fuerza * 0.7, 0.2);
      }`,
  },

  hojas: {
    forma: () => new PlaneGeometry(2, 2, 2, 6),
    vertice: /* glsl */ `
      uniform vec3 haciaSol;
      uniform vec3 luzSol;
      varying vec3 luzHoja;
      mat3 girar(vec3 eje, float angulo) {
        float s = sin(angulo), c = cos(angulo), k = 1.0 - c;
        return mat3(
          k * eje.x * eje.x + c, k * eje.x * eje.y + s * eje.z, k * eje.z * eje.x - s * eje.y,
          k * eje.x * eje.y - s * eje.z, k * eje.y * eje.y + c, k * eje.y * eje.z + s * eje.x,
          k * eje.z * eje.x + s * eje.y, k * eje.y * eje.z - s * eje.x, k * eje.z * eje.z + c);
      }
      void main() {
        // Cae, da vueltas y descansa en el suelo un rato antes de volver a empezar.
        float cae = zona.y / (0.65 + 0.4 * azar.w);
        float total = cae * 1.6;
        float vez = tiempo / total + azar.y;
        float t = fract(vez) * total;
        float tirada = floor(vez) * 3.7 + azar.x * 91.0;
        float suelto = 1.0 - smoothstep(cae - 0.5, cae, t);
        float enAire = min(t, cae);
        vec3 p = vec3((revolver(tirada) - 0.5) * zona.x, 0.0, (revolver(tirada + 2.3) - 0.5) * zona.z);
        float vaiven = enAire * (1.1 + 0.8 * azar.z) + azar.x * 30.0;
        p.xz += viento * enAire + vec2(sin(vaiven), cos(vaiven * 0.8)) * 0.3 * suelto;
        float largo = tamano * (0.7 + 0.6 * azar.z);
        p.y = zona.y * (1.0 - enAire / cae) + 0.006;

        vec3 eje = normalize(vec3(azar.x - 0.5, 0.35, azar.z - 0.5));
        mat3 volteo = girar(eje, enAire * (1.6 + 1.6 * azar.w) + azar.y * 9.0)
          * girar(vec3(1.0, 0.0, 0.0), sin(vaiven * 1.3) * 1.1);
        mat3 echada = girar(vec3(0.0, 1.0, 0.0), azar.x * 6.28) * girar(vec3(1.0, 0.0, 0.0), -1.5708);
        vec4 ojo = modelViewMatrix * vec4(p, 1.0);
        float lejos = -ojo.z;
        if (lejos < 0.35) {
          descartar();
          return;
        }
        float visto = abrir(largo, lejos);
        // Se agranda para que quepa el desenfoque; el dibujo sigue midiendo lo mismo.
        lugar = position.xy * (visto / largo);
        float comba = (0.35 * lugar.x * lugar.x + 0.18 * lugar.y * lugar.y) * (0.5 + suelto * 0.5);
        vec3 local = vec3(lugar.x * 0.62, lugar.y, comba) * largo;
        vec3 tumbada = echada * local;
        vec3 q = p + mix(tumbada, volteo * local, suelto);
        q.y = max(q.y, 0.004);

        vec3 n = normalize(mix(vec3(0.0, 1.0, 0.0), volteo * vec3(-0.7 * lugar.x, -0.36 * lugar.y, 1.0), suelto));
        vec3 haciaCamara = (inverse(modelViewMatrix) * vec4(0.0, 0.0, 0.0, 1.0)).xyz - p;
        n *= sign(dot(n, haciaCamara));
        // La hoja deja pasar parte del sol: a contraluz se enciende.
        float deCara = dot(n, haciaSol);
        luzHoja = luzSol * (max(0.0, deCara) + 0.55 * max(0.0, -deCara)) + 0.75 + 0.25 * n.y;

        float nace = smoothstep(0.0, 0.6, t), muere = smoothstep(total, total - 0.8, t);
        fuerza = nace * muere * apartar(p, lejos) * asomar(vec3(p.x, 0.0, p.z));
        suerte = vec4(azar.xyz, fract(tirada));
        gl_Position = projectionMatrix * modelViewMatrix * vec4(q, 1.0);
      }`,
    fragmento: /* glsl */ `
      varying vec3 luzHoja;
      void main() {
        // Silueta de hoja de haya: ancha en medio, en punta por un lado y con rabito por el otro.
        float y = lugar.y;
        float mitad = 0.78 * pow(max(0.0, 1.0 - y * y), 0.75) * (1.0 - 0.22 * y);
        float diente = 0.025 * sin(y * 46.0);
        float dentro = mitad + diente * step(0.05, mitad) - abs(lugar.x);
        float rabo = min(0.045 - abs(lugar.x), min(y + 1.3, -0.8 - y));
        dentro = max(dentro, rabo);
        float borroso = max(disco * 1.2 / max(1.0 - disco * disco, 0.05), fwidth(dentro));
        float opacidad = smoothstep(-0.5 * borroso, 0.5 * borroso, dentro) * min(1.0, 1.6 / (1.0 + borroso));

        vec3 tinte = mix(vec3(0.62, 0.30, 0.05), vec3(0.55, 0.14, 0.03), smoothstep(0.3, 0.6, suerte.w));
        tinte = mix(tinte, vec3(0.66, 0.47, 0.09), smoothstep(0.65, 0.8, suerte.w));
        tinte = mix(tinte, vec3(0.27, 0.13, 0.06), smoothstep(0.85, 0.95, suerte.w));
        // Nervios: uno a lo largo y otros en espiga.
        float nervio = 1.0 - smoothstep(0.0, 0.05, abs(lugar.x));
        float espiga = abs(fract((y - abs(lugar.x) * 0.8) * 3.5) - 0.5);
        nervio = max(nervio, 0.5 * (1.0 - smoothstep(0.0, 0.1, espiga)));
        tinte *= 1.0 - 0.3 * nervio * (1.0 - disco);
        tinte *= 0.85 + 0.3 * smoothstep(-1.0, 1.0, y);
        salir(tinte * luzHoja * color, opacidad * fuerza, 1.0);
      }`,
  },

  destellos: {
    forma: cuadrado,
    vertice: /* glsl */ `
      void main() {
        // El público, a los dos lados de una pasarela que va a lo largo de Z.
        float lado = azar.x < 0.5 ? -1.0 : 1.0;
        vec3 p = vec3(
          lado * mix(zona.x * 0.45, zona.x, revolver(azar.x * 7.0)),
          zona.y * (0.8 + 0.4 * azar.y),
          (azar.z - 0.5) * zona.z);
        float vez = tiempo / ritmo + azar.w;
        float tirada = floor(vez) + azar.y * 57.0;
        float t = fract(vez) * ritmo - revolver(tirada) * ritmo * 0.8;
        float flash = t > 0.0 && revolver(tirada + 3.1) < 0.6 ? exp(-t * 22.0) : 0.0;
        plantar(p, tamano, flash, vec3(0.0));
        fuerza = flash;
      }`,
    fragmento: /* glsl */ `
      void main() {
        float r = length(lugar);
        vec2 brazo = abs(lugar);
        float estrella = exp(-90.0 * brazo.x * brazo.x) * exp(-5.0 * brazo.y)
          + exp(-90.0 * brazo.y * brazo.y) * exp(-5.0 * brazo.x);
        float halo = exp(-60.0 * r * r) * 1.5 + 0.35 * exp(-7.0 * r) + 0.4 * estrella;
        salir(color, min(1.0, halo * fuerza) * smoothstep(1.0, 0.6, r), 0.0);
      }`,
  },

  vapor: {
    forma: cuadrado,
    vertice: /* glsl */ `
      varying float altura;
      void main() {
        float dura = 7.0 + 5.0 * azar.w;
        float vez = tiempo / dura + azar.x;
        float t = fract(vez);
        // Sale del suelo por varios sitios, alrededor del avatar y nunca encima.
        float giro = (floor(azar.y * 5.0) + 0.3 * azar.z) / 5.0 * 6.2831853;
        float radio = zona.x * 0.5 * (0.55 + 0.45 * azar.z);
        vec3 p = vec3(cos(giro) * radio, t * zona.y, sin(giro) * radio);
        p.xz += viento * t * dura + 0.15 * vec2(sin(vez * 9.0), cos(vez * 7.0));
        float ancho = tamano * (0.45 + 1.1 * t);
        vec4 ojo = modelViewMatrix * vec4(p, 1.0);
        float lejos = -ojo.z;
        if (lejos < 0.6) {
          descartar();
          return;
        }
        ojo.xy += position.xy * ancho;
        altura = (inverse(viewMatrix) * ojo).y;
        fuerza = smoothstep(0.0, 0.15, t) * smoothstep(1.0, 0.45, t) * smoothstep(foco - 0.6, foco + 0.3, lejos);
        disco = 0.0;
        lugar = position.xy;
        suerte = vec4(azar.xyz * 10.0, t);
        gl_Position = projectionMatrix * ojo;
      }`,
    fragmento: /* glsl */ `
      varying float altura;
      float grano(vec2 p) {
        vec2 i = floor(p), f = fract(p);
        f = f * f * (3.0 - 2.0 * f);
        vec4 e = fract(sin(vec4(0.0, 1.0, 57.0, 58.0) + dot(i, vec2(1.0, 57.0))) * 43758.5453);
        return mix(mix(e.x, e.y, f.x), mix(e.z, e.w, f.x), f.y);
      }
      void main() {
        vec2 p = lugar * 1.6 + suerte.xy + vec2(0.0, -suerte.w * 2.5);
        float nube = 0.55 * grano(p) + 0.3 * grano(p * 2.1 + 3.0) + 0.15 * grano(p * 4.3 + 7.0);
        float opacidad = smoothstep(0.25, 0.85, nube) * smoothstep(1.0, 0.15, length(lugar));
        // Sin corte donde el cuadrado se mete en el suelo.
        opacidad *= smoothstep(0.0, 0.4, altura) * fuerza;
        salir(color, opacidad * 0.5, 0.7);
      }`,
  },
};

/** Lo que flota o cae alrededor del avatar. Cada posición sale del tiempo: no se guarda nada. */
export class Aire extends Mesh<InstancedBufferGeometry, ShaderMaterial> {
  private readonly uniformes: Record<string, IUniform>;

  constructor({ tipo, cantidad, tamano, zona, color, viento, ritmo, luz }: DatosDeAire) {
    const { forma, vertice, fragmento } = RECETAS[tipo];
    const uniformes = {
      tiempo: { value: 0 },
      tamano: { value: tamano },
      zona: { value: new Vector3(...zona) },
      viento: { value: new Vector2(...(viento ?? [0, 0])) },
      ritmo: { value: ritmo ?? 4 },
      color: { value: new Color(...color) },
      porPixel: { value: 0.001 },
      figura: { value: new Vector4(0, 0, 0.3, 1.9) },
      foco: { value: 1 },
      apertura: { value: APERTURA },
      haciaSol: { value: new Vector3(0, 1, 0) },
      luzSol: { value: new Color(0, 0, 0) },
      ...luz?.uniformes,
    };
    const material = new ShaderMaterial({
      uniforms: uniformes,
      vertexShader: [luz?.codigo ?? LUZ_IGUAL, VERTICE, vertice].join('\n'),
      fragmentShader: FRAGMENTO + fragmento,
      transparent: true,
      depthWrite: false,
      side: DoubleSide,
      // El color sale ya multiplicado por la opacidad: así una misma mezcla sirve para tapar y sumar.
      blending: CustomBlending,
      blendSrc: OneFactor,
      blendDst: OneMinusSrcAlphaFactor,
    });
    super(new InstancedBufferGeometry(), material);
    this.uniformes = uniformes;
    this.sembrar(forma(), cantidad);
    this.frustumCulled = false;
    // Encima del pelo, que también es translúcido.
    this.renderOrder = 1;
  }

  private sembrar(forma: BufferGeometry, cantidad: number) {
    const { geometry } = this;
    geometry.index = forma.index;
    geometry.setAttribute('position', forma.getAttribute('position'));
    geometry.instanceCount = cantidad;
    const azar = crearAzar(cantidad);
    const valores = Float32Array.from({ length: cantidad * 4 }, azar);
    geometry.setAttribute('azar', new InstancedBufferAttribute(valores, 4));
    forma.dispose();
  }

  /** Lo que alumbra a las hojas: la dirección del sol en los ejes del sitio y su fuerza relativa. */
  alumbrar(haciaSol: Vector3, luzSol: Color) {
    this.uniformes.haciaSol.value.copy(haciaSol);
    this.uniformes.luzSol.value.copy(luzSol);
  }

  encuadrar(caja: Box3) {
    if (caja.isEmpty()) return;
    const { min, max } = caja;
    const mitad = Math.min(0.32, (max.x - min.x) / 2);
    this.uniformes.figura.value.set((min.x + max.x) / 2, (min.z + max.z) / 2, mitad, max.y);
  }

  avanzar(segundos: number) {
    this.uniformes.tiempo.value += segundos;
  }

  /** `alto`: el de la imagen, en píxeles. */
  apuntar(camara: PerspectiveCamera, giro: number, alto: number) {
    this.rotation.y = giro;
    this.updateMatrixWorld();
    this.uniformes.foco.value = distanciaDeEnfoque(camara);
    this.uniformes.porPixel.value = 2 / (camara.projectionMatrix.elements[5] * alto);
  }

  liberar() {
    this.geometry.dispose();
    this.material.dispose();
  }
}
