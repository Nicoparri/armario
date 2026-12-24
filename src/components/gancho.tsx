import type { Hueco } from '@/catalog/tipos';
import estilos from './gancho.module.css';

/** El gancho pasa por encima de la barra, que está a 5 unidades del borde de arriba. */
const GANCHO = 'M50 19v-4.2c0-3.2 5.6-3.4 5.6-8.6a5.6 5.6 0 0 0-11.2 0';

const FORMAS = {
  hombros: `${GANCHO}M50 19L21 35.5c-2.6 1.5-2.2 4.5 1 4.5h56c3.2 0 3.6-3 1-4.5z`,
  pinzas: `${GANCHO}M33 19h34M37 17v8M63 17v8`,
  /** Una balda colgada, para lo que no se puede colgar. */
  balda: `${GANCHO}M50 19L7 88M50 19l43 69M3 88h94`,
};

/** Las pinzas sujetan por delante; lo demás queda detrás de la prenda. */
const formaDe = (hueco: Hueco): keyof typeof FORMAS => {
  if (hueco === 'inferior') return 'pinzas';
  return hueco === 'superior' || hueco === 'exterior' || hueco === 'cuerpo' ? 'hombros' : 'balda';
};

/** De lo que cuelga cada prenda. Ocupa lo mismo que ella: 100 de ancho y la foto a partir de 14. */
export function Gancho({ hueco }: { hueco: Hueco }) {
  const forma = formaDe(hueco);
  return (
    <svg className={estilos.gancho} data-forma={forma} viewBox="0 0 100 114" aria-hidden="true">
      <path d={FORMAS[forma]} />
    </svg>
  );
}
