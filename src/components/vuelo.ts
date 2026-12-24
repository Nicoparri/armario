import type { Articulo, Hueco } from '@/catalog/tipos';
import { articulosDe, huecoDe } from '@/catalog/vestir';
import { useEscena } from '@/estado/escena';
import { tocar, useVestidor } from '@/estado/vestidor';
import { estaQuieto } from '@/hooks/use-quieto';
import { platoActual } from '@/viewer/en-escena';
import estilos from './vuelo.module.css';

/** Metros que abarca la miniatura de cada hueco, y cuánto queda su centro por debajo de la costura. */
const TAMANO: Record<Hueco, { abarca: number; baja: number }> = {
  exterior: { abarca: 0.95, baja: 0.18 },
  superior: { abarca: 0.86, baja: 0.12 },
  cuerpo: { abarca: 1.3, baja: 0 },
  inferior: { abarca: 1.16, baja: 0.08 },
  calzado: { abarca: 0.46, baja: 0 },
  cabeza: { abarca: 0.34, baja: 0 },
  cara: { abarca: 0.24, baja: 0 },
  muneca_izq: { abarca: 0.16, baja: 0 },
  muneca_der: { abarca: 0.16, baja: 0 },
};

const IDA = 400;
const VUELTA = 440;
const FUNDIDO = 150;
/** Parte del vuelo en la que el avatar empieza a cambiar: tarda unos fotogramas. */
const LLEGADA = 0.72;
/** Lo más que espera junto al cuerpo una prenda que tarda en cargarse. */
const PACIENCIA = 1600;

/** Centro y ancho de una imagen cuadrada, en la pantalla. */
type Sitio = { x: number; y: number; ancho: number };

function enElCuerpo(hueco: Hueco): Sitio | null {
  const plato = platoActual();
  const costuras = plato?.costuras(hueco);
  if (!plato || !costuras) return null;
  const [a, b] = costuras;
  const { abarca, baja } = TAMANO[hueco];
  const metro = plato.metro();
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 + baja * metro, ancho: abarca * metro };
}

const imagenDe = (id: string) =>
  document.querySelector<HTMLImageElement>(`img[data-articulo="${CSS.escape(id)}"]`);

/** `null` si no está a la vista. */
function enLaPercha(imagen: HTMLImageElement): Sitio | null {
  const { left, top, width, height } = imagen.getBoundingClientRect();
  const [x, y] = [left + width / 2, top + height / 2];
  const seVe = width > 0 && x > 0 && x < window.innerWidth && y > 0 && y < window.innerHeight;
  return seVe ? { x, y, ancho: width } : null;
}

const colocar = ({ x, y, ancho }: Sitio, base: number, giro = 0) =>
  `translate(${x - base / 2}px, ${y - base / 2}px) rotate(${giro}deg) scale(${ancho / base})`;

/** Espera a que el avatar salga con un artículo puesto, pero no para siempre: puede no cargarse. */
function aQueLoLleve({ id }: Articulo): Promise<void> {
  const plato = platoActual();
  if (!plato || plato.lleva(id)) return Promise.resolve();
  return new Promise((seguir) => {
    const acabar = () => {
      dejar();
      clearTimeout(reloj);
      seguir();
    };
    const dejar = plato.escuchar(() => {
      if (plato.lleva(id)) acabar();
    });
    const reloj = setTimeout(acabar, PACIENCIA);
  });
}

/** Lleva por el aire una copia de la imagen. Solo cambia lo que el navegador mueve sin repintar. */
function volar(imagen: HTMLImageElement, desde: Sitio, hasta: Sitio, duracion: number) {
  const copia = new Image();
  copia.src = imagen.currentSrc || imagen.src;
  copia.alt = '';
  copia.className = estilos.copia;
  const base = Math.max(desde.ancho, hasta.ancho);
  copia.style.width = copia.style.height = `${base}px`;
  document.body.append(copia);

  const giro = Math.max(-14, Math.min(14, (hasta.x - desde.x) / 14));
  const enMedio = {
    x: desde.x + (hasta.x - desde.x) * 0.45,
    // Un arco: primero sube y luego cae en su sitio.
    y: desde.y + (hasta.y - desde.y) * 0.62 - 24,
    ancho: desde.ancho + (hasta.ancho - desde.ancho) * 0.55,
  };
  copia.animate(
    [
      { transform: colocar(desde, base) },
      { transform: colocar(enMedio, base, giro) },
      { transform: colocar(hasta, base) },
    ],
    { duration: duracion, easing: 'cubic-bezier(0.35, 0.05, 0.3, 1)', fill: 'forwards' },
  );
  return copia;
}

/** Cambia su opacidad y, al acabar, la quita. */
function fundir(copia: HTMLElement, pasos: Keyframe[], duration: number) {
  const quitar = () => copia.remove();
  copia.animate(pasos, { duration, fill: 'forwards' }).finished.then(quitar, quitar);
}

const sePuedeVolar = () => !estaQuieto() && 'animate' in Element.prototype;

/** Lo que se quita vuelve del cuerpo a su percha. */
function devolver(articulos: readonly Articulo[]) {
  for (const articulo of articulos) {
    const imagen = imagenDe(articulo.id);
    const [desde, hasta] = [enElCuerpo(huecoDe(articulo)), imagen && enLaPercha(imagen)];
    if (!imagen || !desde || !hasta) continue;
    const copia = volar(imagen, desde, hasta, VUELTA);
    fundir(copia, [{ opacity: 0 }, { opacity: 1, offset: 0.22 }, { opacity: 1 }], VUELTA);
    // En la percha no aparece hasta que llega.
    imagen.animate([{ opacity: 0 }, { opacity: 0, offset: 0.85 }, {}], { duration: VUELTA });
  }
}

/** Deja en su percha solo la sombra de lo que el avatar aún no se ha quitado. Devuelve cómo acabar. */
function retener(articulos: readonly Articulo[]) {
  const sombras = articulos.flatMap(({ id }) => {
    const sombra = { opacity: 0.16, filter: 'grayscale(1)' };
    return imagenDe(id)?.animate([sombra, sombra], { duration: PACIENCIA + IDA }) ?? [];
  });
  return () => sombras.forEach((sombra) => sombra.cancel());
}

/** Pone o quita un artículo, y se ve ir de la percha al cuerpo o al revés. */
export function probarse(articulo: Articulo) {
  const antes = articulosDe(useVestidor.getState().puesto).articulos;
  tocar(articulo);
  if (!sePuedeVolar()) return;
  const ahora = articulosDe(useVestidor.getState().puesto).articulos;
  const salen = antes.filter((otro) => !ahora.includes(otro));
  const imagen = imagenDe(articulo.id);
  const entra = ahora.includes(articulo);
  const [desde, hasta] = [imagen && enLaPercha(imagen), enElCuerpo(huecoDe(articulo))];
  if (!entra || !imagen || !desde || !hasta) {
    devolver(salen);
    return;
  }
  const copia = volar(imagen, desde, hasta, IDA);
  const soltar = retener(salen);
  useEscena.setState(({ volando }) => ({ volando: volando + 1 }));
  setTimeout(async () => {
    useEscena.setState(({ volando }) => ({ volando: volando - 1 }));
    await aQueLoLleve(articulo);
    // Junto al cuerpo se funde con la prenda de verdad.
    fundir(copia, [{ opacity: 1 }, { opacity: 0 }], FUNDIDO);
    soltar();
    devolver(salen);
  }, IDA * LLEGADA);
}
