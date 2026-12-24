import { ADEMANES, DE_SIEMPRE, type Ademan, type NombreDeAdeman } from './ademanes';
import { azar, Muelle, recorrer, suave, vaiven } from './curvas';
import { LADOS, type Lado } from './huesos';
import { MANDOS, espejo, reflejar, type Mando, type Mandos, type Postura } from './mandos';
import { EN_LA_IZQUIERDA, EN_LAS_DOS } from './posturas';

type Azar = ReturnType<typeof azar>;
const entre = (dado: Azar, a: number, b: number) => a + (b - a) * dado();
const acotar = (valor: number, tope: number) => Math.min(tope, Math.max(-tope, valor));

type Apoyo = Lado | 'dos';

/** Partes del cambio de peso en las que cada pie busca su sitio. */
const PASO_DE_ANTES = [0, 0.32] as const;
const PASO_DE_DESPUES = [0.64, 1] as const;

/** Pasa el peso de una pierna a otra cada pocos segundos. */
export class Peso {
  private apoyo: Apoyo;
  private hasta: Postura;
  private desde: Postura;
  private reloj = 0;
  private dura = 1;
  private espera: number;

  /** Con una postura elegida no cambia el peso por su cuenta. */
  private elegida = false;

  constructor(private readonly dado: Azar) {
    this.apoyo = dado() < 0.5 ? 'izq' : 'der';
    this.hasta = this.desde = this.variante();
    this.reloj = this.dura;
    this.espera = entre(dado, 5, 9);
  }

  /** Va a la postura, dando los pasos que hagan falta, y se queda en ella. Con `null`, la deja. */
  adoptar(postura: Postura | null) {
    if (!postura && !this.elegida) return;
    this.elegida = postura !== null;
    if (!postura) {
      this.cambiar();
      return;
    }
    this.desde = { ...this.valores() };
    this.apoyo = (postura.cadera_x ?? 0) < 0 ? 'der' : 'izq';
    this.hasta = postura;
    this.reloj = 0;
    this.dura = 1.3;
  }

  get cambiando() {
    return this.reloj < this.dura;
  }

  /** Llega ya a donde iba. */
  acabar() {
    this.reloj = this.dura;
  }

  /** Nunca se apoya dos veces igual. */
  private variante(): Postura {
    const { apoyo, dado } = this;
    const base = apoyo === 'dos' ? EN_LAS_DOS : EN_LA_IZQUIERDA;
    const fuerza = entre(dado, 0.8, 1.08);
    const postura: Partial<Record<Mando, number>> = {};
    for (const [mando, valor] of Object.entries(base)) postura[mando as Mando] = valor * fuerza;
    if (apoyo !== 'dos') {
      // La pierna libre descansa de varias maneras: más o menos abierta, plana o sobre la punta.
      postura.pie_x_der = entre(dado, 1, 4);
      postura.pie_z_der = entre(dado, 1, 7);
      postura.pie_gira_der = entre(dado, 6, 18);
      postura.talon_der = dado() < 0.35 ? entre(dado, 4, 10) : 0;
      postura.tronco_gira! += entre(dado, -2, 2);
      postura.codo_der! += entre(dado, -4, 5);
      postura.codo_izq = entre(dado, 0, 6);
    }
    return apoyo === 'der' ? espejo(postura) : postura;
  }

  cambiar(apoyo = this.siguiente()) {
    this.desde = { ...this.valores() };
    this.apoyo = apoyo;
    this.hasta = this.variante();
    this.reloj = 0;
    this.dura = entre(this.dado, 2.1, 3);
    this.espera = entre(this.dado, 6, 13);
  }

  private siguiente(): Apoyo {
    if (this.apoyo !== 'dos' && this.dado() < 0.2) return 'dos';
    return this.apoyo === 'izq' ? 'der' : 'izq';
  }

  avanzar(segundos: number, puede: boolean) {
    this.reloj += segundos;
    if (this.elegida || this.reloj < this.dura || !puede) return;
    this.espera -= segundos;
    if (this.espera <= 0) this.cambiar();
  }

  /** En qué parte del cambio se mueve cada cosa: el pie que va a cargar, el cuerpo y el pie que queda libre. */
  private compas(mando: Mando): readonly [number, number] {
    if (/^(pie|talon)/.test(mando)) return mando.endsWith(this.apoyo) ? PASO_DE_ANTES : this.pasoLibre();
    if (mando.startsWith('cadera')) return [0.2, 0.86];
    if (mando.startsWith('tronco')) return [0.25, 0.94];
    return [0.28, 1];
  }

  private pasoLibre() {
    return this.apoyo === 'dos' ? PASO_DE_ANTES : PASO_DE_DESPUES;
  }

  valores(): Postura {
    const u = this.reloj / this.dura;
    const postura: Partial<Record<Mando, number>> = {};
    for (const mando of MANDOS) {
      const [a, b] = [this.desde[mando] ?? 0, this.hasta[mando] ?? 0];
      if (!a && !b) continue;
      const [empieza, acaba] = this.compas(mando);
      postura[mando] = a + (b - a) * suave((u - empieza) / (acaba - empieza));
    }
    for (const lado of LADOS) this.levantar(lado, u, postura);
    return postura;
  }

  /** Un pie que cambia de sitio no resbala: levanta primero el talón y luego la punta. */
  private levantar(lado: Lado, u: number, postura: Partial<Record<Mando, number>>) {
    const cambia = (mando: Mando) => (this.hasta[mando] ?? 0) - (this.desde[mando] ?? 0);
    const largo =
      Math.hypot(cambia(`pie_x_${lado}`), cambia(`pie_z_${lado}`)) +
      0.1 * Math.abs(cambia(`pie_gira_${lado}`));
    const [empieza, acaba] = this.compas(`pie_x_${lado}`);
    const paso = (u - empieza) / (acaba - empieza);
    if (largo < 0.2 || paso <= 0 || paso >= 1) return;
    const subida = (cuando: number) => Math.sin(Math.PI * cuando) ** 2;
    const sube = `pie_sube_${lado}` as const;
    const talon = `talon_${lado}` as const;
    postura[sube] = (postura[sube] ?? 0) + Math.min(2.6, 0.7 + 0.3 * largo) * subida(paso);
    postura[talon] = (postura[talon] ?? 0) + Math.min(20, 6 + 2.4 * largo) * subida(paso ** 0.75);
  }

  sumar(mandos: Mandos) {
    for (const [mando, valor] of Object.entries(this.valores())) mandos[mando as Mando] += valor;
  }
}

/** Entra el aire en algo más de un segundo y medio, sale más despacio y hay una pausa. */
export class Respiracion {
  private momento: number;
  private dura = 4.4;

  constructor(private readonly dado: Azar) {
    this.momento = dado() * this.dura;
  }

  avanzar(segundos: number) {
    this.momento += segundos;
    if (this.momento < this.dura) return;
    this.momento -= this.dura;
    this.dura = entre(this.dado, 3.9, 5);
  }

  sumar(mandos: Mandos) {
    const u = this.momento / this.dura;
    const aire = u < 0.38 ? suave(u / 0.38) : 1 - suave(((u - 0.38) / 0.5) ** 0.85);
    mandos.aire += aire;
    mandos.tronco_inclina -= 0.8 * aire;
    mandos.cabeza_inclina -= 0.4 * aire;
    for (const lado of LADOS) {
      mandos[`hombro_${lado}`] += 1.1 * aire;
      mandos[`separa_${lado}`] += 0.7 * aire;
    }
  }
}

/** Nadie está quieto del todo: el cuerpo corrige su equilibrio sin parar. */
export function balancear(mandos: Mandos, reloj: number) {
  const v = (periodo: number, fase: number) => vaiven(reloj, periodo, fase);
  mandos.cadera_x += 0.4 * v(6.1, 0);
  mandos.cadera_z += 0.35 * v(5.3, 1);
  mandos.cadera_gira += 0.5 * v(8.3, 2);
  mandos.tronco_gira += 0.8 * v(7.1, 3);
  mandos.tronco_ladea += 0.5 * v(6.7, 4);
  mandos.tronco_inclina += 0.5 * v(5.9, 5);
  mandos.cabeza_ladea += 0.8 * v(7.7, 6);
  LADOS.forEach((lado, i) => {
    mandos[`adelanta_${lado}`] += 0.9 * v(4.7, 7 + i * 5);
    mandos[`codo_${lado}`] += 1.2 * v(5.7, 8 + i * 5);
    mandos[`muneca_${lado}`] += 2.2 * v(4.1, 9 + i * 5);
    mandos[`puno_${lado}`] += 2.5 * v(6.3, 10 + i * 5);
    mandos[`onda_${lado}`] += 2.2 * v(3.7, 11 + i * 5);
  });
}

/** Hacia dónde queda la cámara, en grados: a su izquierda y hacia abajo. */
export type Direccion = { gira: number; inclina: number };

/** Mira a quien le mira: primero los ojos, luego la cabeza y un poco el tronco. */
export class Mirada {
  private readonly ojosGira = new Muelle(5, 1);
  private readonly ojosInclina = new Muelle(5, 1);
  private readonly gira = new Muelle(0.95, 0.9);
  private readonly inclina = new Muelle(0.95, 0.9);
  private readonly tronco = new Muelle(0.55, 1);
  private desvio: Direccion = { gira: 0, inclina: 0 };
  private cambio = 0;
  /** Se ha movido lo bastante como para que acompañe un parpadeo. */
  salto = false;

  constructor(private readonly dado: Azar) {}

  avanzar(segundos: number, camara: Direccion, atencion: number) {
    this.salto = false;
    this.cambio -= segundos;
    if (this.cambio <= 0) {
      const { dado } = this;
      // Casi siempre mira a los ojos; a veces se le va un poco la vista.
      const lejos = dado() < 0.3 ? 1 : 0.25;
      this.desvio = { gira: entre(dado, -11, 11) * lejos, inclina: entre(dado, -3, 6) * lejos };
      this.cambio = entre(dado, 1.4, lejos === 1 ? 2.4 : 5);
      this.salto = lejos === 1 && dado() < 0.5;
    }
    // Si la cámara se va detrás, deja de buscarla y vuelve al frente.
    const a = Math.abs(camara.gira);
    const alcanza = atencion * (1 - suave((a - 70) / 45));
    const gira = (acotar(camara.gira, 75) + this.desvio.gira) * alcanza;
    const inclina = (acotar(camara.inclina, 25) + this.desvio.inclina) * alcanza;
    this.gira.seguir(acotar(gira * 0.62, 40), segundos);
    this.inclina.seguir(inclina * 0.5, segundos);
    this.tronco.seguir(acotar(gira * 0.14, 9), segundos);
    this.ojosGira.seguir(acotar(gira - this.gira.valor, 24), segundos);
    this.ojosInclina.seguir(acotar(inclina - this.inclina.valor, 14), segundos);
  }

  sumar(mandos: Mandos) {
    mandos.cabeza_gira += this.gira.valor;
    mandos.cabeza_inclina += this.inclina.valor;
    mandos.tronco_gira += this.tronco.valor;
    mandos.ojos_gira += this.ojosGira.valor;
    mandos.ojos_inclina += this.ojosInclina.valor;
  }
}

const CIERRA = 0.07;
const CERRADO = 0.035;
const ABRE = 0.17;

export class Parpadeo {
  private momento = -2;

  constructor(private readonly dado: Azar) {}

  avanzar(segundos: number, salto: boolean) {
    const abierto = this.momento < 0;
    this.momento += segundos;
    if (abierto && salto) this.momento = Math.max(this.momento, -0.03);
    if (this.momento > CIERRA + CERRADO + ABRE) {
      this.momento = this.dado() < 0.12 ? -0.12 : -entre(this.dado, 2.2, 6.2);
    }
  }

  sumar(mandos: Mandos) {
    const t = this.momento;
    if (t <= 0) return;
    const cierre = t < CIERRA ? suave(t / CIERRA) : 1 - suave((t - CIERRA - CERRADO) / ABRE);
    mandos.parpado = Math.max(mandos.parpado, cierre);
  }
}

/** Lo que cuelga llega tarde: los brazos siguen al tronco y se pasan un poco al parar. */
export class Inercia {
  private readonly giro = new Muelle(0.95, 0.32);
  private readonly lado = new Muelle(0.95, 0.32);
  private readonly frente = new Muelle(0.95, 0.32);
  private puesta = false;

  /** Al final, cuando ya se sabe dónde está el tronco. */
  aplicar(mandos: Mandos, segundos: number) {
    const gira = mandos.cadera_gira + mandos.tronco_gira;
    const { cadera_x: x, cadera_z: z } = mandos;
    if (!this.puesta) {
      this.giro.poner(gira);
      this.lado.poner(x);
      this.frente.poner(z);
      this.puesta = true;
    }
    const girado = acotar(gira - this.giro.seguir(gira, segundos), 14);
    const ladeado = acotar(x - this.lado.seguir(x, segundos), 5);
    const adelantado = acotar(z - this.frente.seguir(z, segundos), 5);
    for (const [lado, signo] of [['izq', 1], ['der', -1]] as const) {
      mandos[`adelanta_${lado}`] += 0.55 * signo * girado - 0.9 * adelantado;
      mandos[`separa_${lado}`] -= Math.max(-1.5, 0.8 * signo * ladeado);
    }
  }
}

/** Segundos en los que se desvanece un ademán interrumpido. */
const CORTE = 0.75;

/** Ejecuta los ademanes, de uno en uno, y se inventa alguno cuando nadie le pide nada. */
export class Repertorio {
  private actual: { ademan: Ademan; reflejado: boolean; momento: number; corte: number } | null =
    null;
  private cola: { nombre: NombreDeAdeman; reflejado: boolean }[] = [];
  private espera: number;
  private ultimo = '';

  constructor(private readonly dado: Azar) {
    this.espera = entre(dado, 8, 14);
  }

  get ocupado() {
    return this.actual !== null;
  }

  /** Lo que se acaba de pedir sustituye a lo que aún no ha empezado. */
  pedir(nombre: NombreDeAdeman) {
    const reflejado = nombre !== 'mirarseLaMuneca' && nombre !== 'saludar' && this.dado() < 0.5;
    this.cola = [{ nombre, reflejado }];
  }

  /** Deja lo que esté haciendo, sin tirones, y lo que tuviera pendiente. */
  cortar() {
    this.cola = [];
    if (this.actual) this.actual.corte ||= 1e-6;
  }

  avanzar(segundos: number, puede: boolean) {
    const { actual } = this;
    if (actual) {
      actual.momento += segundos;
      if (actual.corte) actual.corte += segundos / CORTE;
      if (actual.momento >= actual.ademan.dura || actual.corte >= 1) this.actual = null;
    }
    if (this.actual || !puede) return;
    this.espera -= segundos;
    if (this.espera <= 0) {
      const nombres = Object.keys(DE_SIEMPRE).filter((nombre) => nombre !== this.ultimo);
      this.ultimo = nombres[Math.floor(this.dado() * nombres.length)];
      this.pedir(this.ultimo as NombreDeAdeman);
    }
    const pedido = this.cola.shift();
    if (!pedido) return;
    const { nombre, reflejado } = pedido;
    this.actual = { ademan: ADEMANES[nombre], reflejado, momento: 0, corte: 0 };
    this.espera = entre(this.dado, 11, 22);
  }

  /** De 0 a 1, cuánto caso hace a la cámara. */
  get atencion() {
    const { actual } = this;
    return actual?.ademan.distrae ? 1 - recorrer(actual.ademan.distrae, actual.momento) : 1;
  }

  sumar(mandos: Mandos) {
    if (!this.actual) return;
    const { ademan, reflejado, momento, corte } = this.actual;
    const queda = 1 - suave(corte);
    for (const [mando, claves] of Object.entries(ademan.curvas)) {
      const valor = recorrer(claves, momento) * queda;
      const destino = reflejado ? reflejar(mando as Mando) : { mando: mando as Mando, signo: 1 };
      mandos[destino.mando] += valor * destino.signo;
    }
  }
}
