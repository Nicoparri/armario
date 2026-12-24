import { router } from 'expo-router';
import { useEffect, useState } from 'react';

import { AMBIENTE_INICIAL, buscarAmbiente } from '@/ambientes/ambientes';
import { articulosDe } from '@/catalog/vestir';
import { AMedida } from '@/components/a-medida';
import { Boton, BotonIcono } from '@/components/boton';
import { Conjunto } from '@/components/conjunto';
import { Icono } from '@/components/icono';
import { OpcionesOutfit } from '@/components/opciones-outfit';
import { Panel } from '@/components/panel';
import { filtrarOutfits, SIN_FILTRO, type Outfit } from '@/db/outfits';
import { avisar } from '@/estado/avisos';
import { filtrarOutfitsPor, useFiltroOutfits } from '@/estado/filtros';
import { alternarFavorito, etiquetasEnUso, useOutfits } from '@/estado/outfits';
import { lleva, ponerse } from '@/estado/ponerse';
import { reabrirPortada, usePortadas } from '@/estado/portadas';
import { retratarPendientes } from '@/estado/retratos';
import { useVestidor } from '@/estado/vestidor';
import { PANTALLA_ANCHA, useOscuro } from '@/hooks/use-media';
import { useTitulo } from '@/hooks/use-titulo';
import { tonoDe } from '@/theme/papel';
import { crearTema } from '@/theme/tema';
import { enfocarTitulo } from '@/utils/foco';
import { useEnEscena } from '@/viewer/en-escena';
import estilos from './outfits.module.css';

const contar = (cuantos: number) => (cuantos === 1 ? '1 prenda' : `${cuantos} prendas`);

function abrir(outfit: Outfit) {
  ponerse(outfit);
  // En pantalla ancha el avatar ya está a la vista.
  if (!window.matchMedia(PANTALLA_ANCHA).matches) router.navigate('/');
}

export function Outfits() {
  useTitulo('Outfits');
  const { outfits, leidos } = useOutfits();
  const filtro = useFiltroOutfits();
  const portadas = usePortadas();
  const plato = useEnEscena((estado) => estado.plato);
  const [elegido, setElegido] = useState<string | null>(null);
  const conOpciones = outfits.find(({ id }) => id === elegido);
  const vistos = filtrarOutfits(outfits, filtro);

  useEffect(() => {
    if (plato) retratarPendientes();
  }, [plato, outfits, portadas]);

  return (
    <Panel reparto="pagina">
      <div className={estilos.pantalla}>
        <header className={estilos.cabecera}>
          <h1 tabIndex={-1}>Outfits</h1>
          {outfits.length > 1 && (
            <Boton icono="comparar" onClick={() => router.navigate('/comparar')}>
              Comparar
            </Boton>
          )}
        </header>

        {outfits.length > 0 && <Filtros outfits={outfits} />}
        {vistos.length > 0 && (
          <ul className={estilos.lista}>
            {vistos.map((outfit) => (
              <Carta key={outfit.id} outfit={outfit} alPedirOpciones={() => setElegido(outfit.id)} />
            ))}
          </ul>
        )}
        {leidos && outfits.length === 0 && (
          <div className={estilos.vacio}>
            <p>Viste el avatar, pulsa Guardar y ponle un nombre. Aparecerá aquí para volver a llevarlo.</p>
            <Boton tipo="principal" onClick={() => router.navigate('/')}>
              Ir al vestidor
            </Boton>
          </div>
        )}
        {outfits.length > 0 && vistos.length === 0 && (
          <div className={estilos.vacio}>
            <p>Ningún outfit cumple todo lo elegido.</p>
            <Boton
              onClick={() => {
                enfocarTitulo();
                filtrarOutfitsPor(SIN_FILTRO);
              }}
            >
              Ver todos
            </Boton>
          </div>
        )}
      </div>

      {conOpciones && <OpcionesOutfit outfit={conOpciones} alCerrar={() => setElegido(null)} />}
    </Panel>
  );
}

function Filtros({ outfits }: { outfits: readonly Outfit[] }) {
  const filtro = useFiltroOutfits();
  const etiquetas = etiquetasEnUso(outfits);
  const hayFavoritos = outfits.some(({ favorito }) => favorito);
  // Una etiqueta elegida que ya no lleva ninguno se tiene que poder quitar.
  const todas = [...new Set([...etiquetas, ...filtro.etiquetas])];
  if (!hayFavoritos && !filtro.favoritos && todas.length === 0) return null;

  const alternar = (etiqueta: string) =>
    filtrarOutfitsPor({
      ...filtro,
      etiquetas: filtro.etiquetas.includes(etiqueta)
        ? filtro.etiquetas.filter((otra) => otra !== etiqueta)
        : [...filtro.etiquetas, etiqueta],
    });
  return (
    <div className={estilos.filtros} role="group" aria-label="Filtrar outfits">
      {(hayFavoritos || filtro.favoritos) && (
        <button
          type="button"
          aria-pressed={filtro.favoritos}
          onClick={() => filtrarOutfitsPor({ ...filtro, favoritos: !filtro.favoritos })}
        >
          <Icono nombre="favorito" relleno={filtro.favoritos} />
          Favoritos
        </button>
      )}
      {todas.map((etiqueta) => (
        <button
          key={etiqueta}
          type="button"
          aria-pressed={filtro.etiquetas.includes(etiqueta)}
          onClick={() => alternar(etiqueta)}
        >
          {etiqueta}
        </button>
      ))}
    </div>
  );
}

function Carta({ outfit, alPedirOpciones }: { outfit: Outfit; alPedirOpciones: () => void }) {
  const { articulos, faltan } = articulosDe(outfit.articulos);
  const puesto = useVestidor((estado) => lleva(estado, outfit));
  const portada = usePortadas(({ portadas }) => portadas[outfit.id]);
  const oscuro = useOscuro();
  const { id, nombre, favorito, etiquetas } = outfit;
  // La etiqueta es del color del sitio en el que está hecha la foto.
  const sitio = buscarAmbiente(outfit.ambiente) ?? buscarAmbiente(AMBIENTE_INICIAL)!;
  const { acento, sobreAcento } = crearTema(sitio, oscuro, tonoDe(articulos));
  const cuantas = faltan
    ? `${contar(articulos.length)}, ${faltan === 1 ? 'falta 1' : `faltan ${faltan}`}`
    : contar(articulos.length);

  return (
    <li
      className={estilos.carta}
      data-puesto={puesto}
      style={{ '--acento': acento, '--sobre-acento': sobreAcento }}
    >
      <button type="button" className={estilos.abrir} onClick={() => abrir(outfit)}>
        <span className={estilos.foto}>
          {portada ? (
            <img
              src={portada.url}
              alt=""
              decoding="async"
              draggable={false}
              onError={() => reabrirPortada(id)}
            />
          ) : (
            <Conjunto articulos={articulos} />
          )}
        </span>
        <span className={estilos.nombre}>
          <AMedida texto={nombre} ancho={98} cuerpo={18} minimo={10} maximo={26} />
        </span>
        <span className={estilos.detalle}>
          {puesto && <b>Puesto. </b>}
          {cuantas}
        </span>
        {etiquetas.length > 0 && <span className={estilos.etiquetas}>{etiquetas.join(', ')}</span>}
      </button>
      <span className={estilos.mandos}>
        <BotonIcono
          flota
          icono="favorito"
          relleno={favorito}
          etiqueta={`Favorito: ${nombre}`}
          aria-pressed={favorito}
          onClick={() =>
            alternarFavorito(id).catch(() => avisar('No se ha podido guardar en este dispositivo.'))
          }
        />
        <BotonIcono
          flota
          icono="opciones"
          etiqueta={`Opciones de ${nombre}`}
          aria-haspopup="dialog"
          onClick={alPedirOpciones}
        />
      </span>
    </li>
  );
}
