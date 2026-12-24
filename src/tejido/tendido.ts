import { Hilo, type Punto } from './hilo';

export type Lado = 'izquierda' | 'derecha';

/** Dónde caben las etiquetas de un lado: el borde por el que se atan y su sitio a lo alto. */
export type Hueco = { borde: number; arriba: number; abajo: number };
export type Zona = Record<Lado, Hueco> & {
  /** De una etiqueta, en píxeles. */
  ancho: number;
  alto: number;
};

/** Una etiqueta y el punto de la prenda al que va atada. */
export type Atada = { id: string; lado: Lado; costura: Punto };
export type Tendida = { id: string; x: number; y: number; costura: Punto; trazo: string };

const SEPARACION = 8;
/** Cuanto mayor, antes llega: la prenda manda y la etiqueta la sigue. */
const RITMO = { costura: 20, etiqueta: 9 };

type Marca = { nudo: Punto; costura: Punto; hilo: Hilo };

/** Reparte unas alturas para que ninguna pise a otra ni se salga, moviéndolas lo menos posible. */
export function repartir(alturas: readonly number[], alto: number, { arriba, abajo }: Hueco) {
  const paso = alto + SEPARACION;
  const orden = alturas.map((altura, i) => ({ altura, i })).sort((a, b) => a.altura - b.altura);
  const puestas: number[] = [];
  orden.forEach(({ altura }, n) => {
    puestas.push(Math.max(altura, n ? puestas[n - 1] + paso : arriba));
  });
  for (let n = puestas.length - 1, tope = abajo - alto; n >= 0; n--, tope -= paso) {
    puestas[n] = Math.min(puestas[n], tope);
  }
  const repartidas = [...alturas];
  orden.forEach(({ i }, n) => (repartidas[i] = puestas[n]));
  return repartidas;
}

const seguir = (de: Punto, a: Punto, segundos: number, ritmo: number): Punto => {
  const parte = 1 - Math.exp(-segundos * ritmo);
  return { x: de.x + (a.x - de.x) * parte, y: de.y + (a.y - de.y) * parte };
};

/** Las etiquetas de la ropa puesta, a los lados del avatar, cada una con su hilo. */
export class Tendido {
  private readonly marcas = new Map<string, Marca>();

  /** Con `quieto`, todo va directo a su sitio. */
  avanzar(atadas: readonly Atada[], zona: Zona, segundos: number, quieto: boolean): Tendida[] {
    const { marcas } = this;
    for (const id of marcas.keys()) if (!atadas.some((atada) => atada.id === id)) marcas.delete(id);

    return (['izquierda', 'derecha'] as const).flatMap((lado) => {
      const suyas = atadas.filter((atada) => atada.lado === lado);
      const alturas = repartir(
        suyas.map(({ costura }) => costura.y - zona.alto / 2),
        zona.alto,
        zona[lado],
      );
      return suyas.map(({ id, costura }, i) => {
        const destino = { x: zona[lado].borde, y: alturas[i] + zona.alto / 2 };
        const marca = this.marcar(id, costura, destino, segundos, quieto);
        const { x, y } = marca.nudo;
        return {
          id,
          x: lado === 'izquierda' ? x - zona.ancho : x,
          y: y - zona.alto / 2,
          costura: marca.costura,
          trazo: marca.hilo.trazo,
        };
      });
    });
  }

  private marcar(id: string, costura: Punto, destino: Punto, segundos: number, quieto: boolean) {
    let marca = this.marcas.get(id);
    if (!marca) {
      // Sale de la prenda, desenrollando su hilo.
      marca = { nudo: costura, costura, hilo: new Hilo(costura, costura) };
      this.marcas.set(id, marca);
    }
    if (quieto) {
      Object.assign(marca, { nudo: destino, costura });
      marca.hilo.tender(destino, costura);
      return marca;
    }
    marca.costura = seguir(marca.costura, costura, segundos, RITMO.costura);
    marca.nudo = seguir(marca.nudo, destino, segundos, RITMO.etiqueta);
    marca.hilo.avanzar(segundos, marca.nudo, marca.costura);
    return marca;
  }
}
