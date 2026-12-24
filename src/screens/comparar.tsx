import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useMemo, useRef } from 'react';

import { buscarArticulo } from '@/catalog/catalogo';
import { HUECOS, type Hueco } from '@/catalog/tipos';
import { articulosDe, llevaPuesto, sinRetirados, type Puesto } from '@/catalog/vestir';
import { Boton } from '@/components/boton';
import { Icono } from '@/components/icono';
import { Panel } from '@/components/panel';
import { HUECO } from '@/components/secciones';
import { useEscena } from '@/estado/escena';
import { useOutfits } from '@/estado/outfits';
import { ponerse } from '@/estado/ponerse';
import { hayRopa, useVestidor } from '@/estado/vestidor';
import { PANTALLA_ANCHA, useMedia } from '@/hooks/use-media';
import { useTapa } from '@/hooks/use-tapa';
import { useTitulo } from '@/hooks/use-titulo';
import { rutaPublica } from '@/utils/ruta-publica';
import { volver } from '@/utils/volver';
import estilos from './comparar.module.css';

/** Lo que lleva puesto el avatar, que puede no estar guardado. */
const PUESTO = 'puesto';

type Conjunto = { id: string; nombre: string; articulos: Puesto };

function useConjuntos(): Conjunto[] {
  const { puesto, outfitId } = useVestidor();
  const outfits = useOutfits((estado) => estado.outfits);
  return useMemo(() => {
    const abierto = outfits.find(({ id }) => id === outfitId);
    // Si es justo un outfit guardado, saldría dos veces.
    const suelto = hayRopa(puesto) && !(abierto && llevaPuesto(puesto, abierto.articulos));
    return [
      ...(suelto ? [{ id: PUESTO, nombre: 'Lo que llevas puesto', articulos: puesto }] : []),
      ...outfits,
    ];
  }, [puesto, outfitId, outfits]);
}

/** Dos outfits, uno al lado del otro, y en qué se diferencian. */
export function Comparar() {
  useTitulo('Comparar');
  const pedidos = useLocalSearchParams<{ a?: string; b?: string }>();
  const outfitId = useVestidor((estado) => estado.outfitId);
  const leidos = useOutfits((estado) => estado.leidos);
  const conjuntos = useConjuntos();
  const buscar = (id?: string | null) => conjuntos.find((conjunto) => conjunto.id === id);
  const a = buscar(pedidos.a) ?? buscar(PUESTO) ?? buscar(outfitId) ?? conjuntos.at(0);
  const b = buscar(pedidos.b) ?? conjuntos.find((conjunto) => conjunto !== a);

  useEffect(() => {
    if (a && b) {
      useEscena.setState({ comparados: [sinRetirados(a.articulos), sinRetirados(b.articulos)] });
    }
  }, [a, b]);
  useEffect(() => () => useEscena.setState({ comparados: null }), []);

  if (!a || !b) {
    return (
      <Panel reparto="flota">
        {leidos && (
          <div className={estilos.vacio}>
            <h1 tabIndex={-1}>Comparar</h1>
            <p>Hacen falta dos outfits. Guarda otro y vuelve.</p>
            <Boton tipo="principal" onClick={() => router.navigate('/')}>
              Ir al vestidor
            </Boton>
          </div>
        )}
      </Panel>
    );
  }

  const elegir = (lado: 'a' | 'b', id: string) => {
    const [suyo, otro] = lado === 'a' ? [a, b] : [b, a];
    // Elegir el que está al otro lado los cambia de sitio.
    const cambio = otro.id === id ? suyo.id : otro.id;
    router.setParams(lado === 'a' ? { a: id, b: cambio } : { a: cambio, b: id });
  };
  return (
    <>
      <Cabecera />
      <Panel reparto="flota">
        <div className={estilos.panel}>
          <div className={estilos.lados}>
            <Lado lado="a" conjunto={a} conjuntos={conjuntos} alElegir={elegir} />
            <Lado lado="b" conjunto={b} conjuntos={conjuntos} alElegir={elegir} />
          </div>
          <Diferencias a={a.articulos} b={b.articulos} />
          <div className={estilos.lados}>
            <Ponerse conjunto={a} />
            <Ponerse conjunto={b} />
          </div>
        </div>
      </Panel>
    </>
  );
}

/** Aparte, para que se mida en cuanto aparece: al entrar por su dirección, los outfits tardan en leerse. */
function Cabecera() {
  const ancha = useMedia(PANTALLA_ANCHA);
  const cabecera = useRef<HTMLElement>(null);
  useTapa(cabecera, ancha ? null : 'arriba');
  return (
    <header ref={cabecera} className={estilos.cabecera}>
      <h1 tabIndex={-1}>Comparar</h1>
      <Boton tipo="principal" onClick={volver}>
        Hecho
      </Boton>
    </header>
  );
}

type PropsLado = {
  lado: 'a' | 'b';
  conjunto: Conjunto;
  conjuntos: readonly Conjunto[];
  alElegir: (lado: 'a' | 'b', id: string) => void;
};

function Lado({ lado, conjunto, conjuntos, alElegir }: PropsLado) {
  return (
    <span className={estilos.lado}>
      <select
        aria-label={lado === 'a' ? 'Outfit de la izquierda' : 'Outfit de la derecha'}
        value={conjunto.id}
        onChange={({ target }) => alElegir(lado, target.value)}
      >
        {conjuntos.map(({ id, nombre }) => (
          <option key={id} value={id}>
            {nombre}
          </option>
        ))}
      </select>
      <Icono nombre="desplegar" />
    </span>
  );
}

function Diferencias({ a, b }: { a: Puesto; b: Puesto }) {
  const huecos = HUECOS.filter((hueco) => buscarArticulo(a[hueco] ?? '') ?? buscarArticulo(b[hueco] ?? ''));
  return (
    <ul className={estilos.diferencias}>
      {huecos.map((hueco) => (
        <li key={hueco} data-igual={a[hueco] === b[hueco]}>
          <Prenda hueco={hueco} puesto={a} />
          <span className={estilos.hueco}>
            {HUECO[hueco]}
            {a[hueco] === b[hueco] && <small>Igual</small>}
          </span>
          <Prenda hueco={hueco} puesto={b} />
        </li>
      ))}
    </ul>
  );
}

function Prenda({ hueco, puesto }: { hueco: Hueco; puesto: Puesto }) {
  const articulo = buscarArticulo(puesto[hueco] ?? '');
  if (!articulo) return <span className={estilos.nada}>Nada</span>;
  return (
    <span className={estilos.prenda}>
      <img src={rutaPublica(articulo.thumb)} alt="" decoding="async" draggable={false} />
      <span>{articulo.name}</span>
    </span>
  );
}

function Ponerse({ conjunto }: { conjunto: Conjunto }) {
  const outfit = useOutfits(({ outfits }) => outfits.find(({ id }) => id === conjunto.id));
  const cuantas = articulosDe(conjunto.articulos).articulos.length;
  return (
    <Boton
      disabled={cuantas === 0}
      onClick={() => {
        if (outfit) ponerse(outfit);
        router.navigate('/');
      }}
    >
      {outfit ? 'Ponérmelo' : 'Seguir con este'}
    </Boton>
  );
}
