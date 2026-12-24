import { buscarAmbiente } from '@/ambientes/ambientes';
import { llevaPuesto } from '@/catalog/vestir';
import type { Outfit } from '@/db/outfits';
import type { Sesion } from '@/db/sesion';
import { avisar } from './avisos';
import { useOutfits } from './outfits';
import { preferir } from './preferencias';
import { abrirOutfit, hayRopa, ofrecerVolver, ofrecido, useVestidor } from './vestidor';

export const lleva = ({ puesto, outfitId }: Sesion, { id, articulos }: Outfit) =>
  outfitId === id && llevaPuesto(puesto, articulos);

function describir({ nombre }: Outfit, faltan: number) {
  if (faltan === 0) return `«${nombre}» puesto`;
  if (faltan === 1) return 'Abierto sin 1 prenda que ya no está en el armario';
  return `Abierto sin ${faltan} prendas que ya no están en el armario`;
}

/** Si lo que se llevaba no está en ningún outfit, se puede volver a ello: si no, se perdería. */
function cambiarse(outfit: Outfit) {
  // Al abrir varios seguidos, lo que se puede perder es lo de antes del primero.
  const anterior = ofrecido() ?? useVestidor.getState();
  const guardado = useOutfits
    .getState()
    .outfits.some(({ articulos }) => llevaPuesto(anterior.puesto, articulos));
  const faltan = abrirOutfit(outfit);
  const texto = describir(outfit, faltan);
  if (hayRopa(anterior.puesto) && !guardado) ofrecerVolver(anterior, texto, 'Deshacer');
  else if (faltan > 0) avisar(texto);
}

/** Viste el avatar con un outfit guardado y lo lleva a su sitio, si tiene uno. */
export function ponerse(outfit: Outfit) {
  if (!lleva(useVestidor.getState(), outfit)) cambiarse(outfit);
  if (buscarAmbiente(outfit.ambiente)) preferir({ ambiente: outfit.ambiente! });
}
