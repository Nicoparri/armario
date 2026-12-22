import { router } from 'expo-router';
import { useState } from 'react';

import { articulosDe, llevaPuesto } from '@/catalog/vestir';
import { Boton, BotonIcono } from '@/components/boton';
import { Conjunto } from '@/components/conjunto';
import { Icono } from '@/components/icono';
import { OpcionesOutfit } from '@/components/opciones-outfit';
import type { Outfit } from '@/db/outfits';
import type { Sesion } from '@/db/sesion';
import { avisar } from '@/estado/avisos';
import { useOutfits } from '@/estado/outfits';
import { abrirOutfit, hayRopa, ofrecerVolver, ofrecido, useVestidor } from '@/estado/vestidor';
import { PANTALLA_ANCHA } from '@/hooks/use-media';
import { useTitulo } from '@/hooks/use-titulo';
import estilos from './outfits.module.css';

const contar = (cuantos: number) => (cuantos === 1 ? '1 artículo' : `${cuantos} artículos`);

function describir({ nombre }: Outfit, faltan: number) {
  if (faltan === 0) return `«${nombre}» puesto`;
  if (faltan === 1) return 'Abierto sin 1 artículo que ya no está en el armario';
  return `Abierto sin ${faltan} artículos que ya no están en el armario`;
}

const lleva = ({ puesto, outfitId }: Sesion, { id, articulos }: Outfit) =>
  outfitId === id && llevaPuesto(puesto, articulos);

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

function ponerse(outfit: Outfit) {
  if (!lleva(useVestidor.getState(), outfit)) cambiarse(outfit);
  // En pantalla ancha el avatar ya está a la vista.
  if (!window.matchMedia(PANTALLA_ANCHA).matches) router.navigate('/');
}

export function Outfits() {
  useTitulo('Outfits');
  const { outfits, leidos } = useOutfits();
  const [elegido, setElegido] = useState<string | null>(null);
  const conOpciones = outfits.find(({ id }) => id === elegido);

  return (
    <div className={estilos.pantalla}>
      <header className={estilos.cabecera}>
        <h1 tabIndex={-1}>Outfits</h1>
        {outfits.length > 0 && <p>{outfits.length === 1 ? '1 guardado' : `${outfits.length} guardados`}</p>}
      </header>

      {outfits.length > 0 ? (
        <ul className={estilos.lista}>
          {outfits.map((outfit) => (
            <Carta key={outfit.id} outfit={outfit} alPedirOpciones={() => setElegido(outfit.id)} />
          ))}
        </ul>
      ) : (
        leidos && (
          <div className={estilos.vacio}>
            <p>Viste el avatar, pulsa Guardar y ponle un nombre. Aparecerá aquí para volver a llevarlo.</p>
            <Boton onClick={() => router.navigate('/')}>Ir al vestidor</Boton>
          </div>
        )
      )}

      {conOpciones && <OpcionesOutfit outfit={conOpciones} alCerrar={() => setElegido(null)} />}
    </div>
  );
}

function Carta({ outfit, alPedirOpciones }: { outfit: Outfit; alPedirOpciones: () => void }) {
  const { articulos, faltan } = articulosDe(outfit.articulos);
  const puesto = useVestidor((estado) => lleva(estado, outfit));
  const detalle = faltan
    ? `${contar(articulos.length)}, ${faltan === 1 ? 'falta 1' : `faltan ${faltan}`}`
    : contar(articulos.length);

  return (
    <li className={estilos.carta} data-puesto={puesto}>
      <button type="button" className={estilos.abrir} onClick={() => ponerse(outfit)}>
        <Conjunto articulos={articulos} />
        {puesto && (
          <span className={estilos.marca}>
            <Icono nombre="puesto" />
            Puesto
          </span>
        )}
        <span className={estilos.nombre}>{outfit.nombre}</span>
        <span className={estilos.detalle}>{detalle}</span>
      </button>
      <BotonIcono
        icono="opciones"
        etiqueta={`Opciones de ${outfit.nombre}`}
        aria-haspopup="dialog"
        onClick={alPedirOpciones}
      />
    </li>
  );
}
