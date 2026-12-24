import { useEffect, useRef, type RefObject } from 'react';

import { CATEGORIAS, COLORES, type Articulo, type Hueco } from '@/catalog/tipos';
import { huecoDe } from '@/catalog/vestir';
import { mirar } from '@/estado/escena';
import { PANTALLA_ANCHA, useMedia } from '@/hooks/use-media';
import { Tendido, type Lado, type Zona } from '@/tejido/tendido';
import { useEnEscena } from '@/viewer/en-escena';
import type { Plato } from '@/viewer/plato';
import { AMedida } from './a-medida';
import estilos from './etiquetas.module.css';

/** Siempre el mismo, para que las etiquetas no salten de lado al girar. */
const LADO: Record<Hueco, Lado> = {
  cabeza: 'izquierda',
  cara: 'derecha',
  exterior: 'derecha',
  superior: 'izquierda',
  cuerpo: 'izquierda',
  inferior: 'derecha',
  calzado: 'izquierda',
  muneca_izq: 'derecha',
  muneca_der: 'izquierda',
};

/**
 * Píxeles. Arriba dejan sitio a los botones, a la derecha, y al rótulo, a la izquierda: lo que se dice
 * aquí es lo que mide con un nombre corto, para que no suban y bajen con cada cambio de ropa.
 */
const EN_ESTRECHA = { ancho: 86, alto: 44, orilla: 8, izquierda: 132, derecha: 232, hueco: 26 };
const EN_ANCHA = { ancho: 156, alto: 52, orilla: 16, izquierda: 170, derecha: 232, hueco: 70 };
/** Metros del centro del avatar a sus manos. */
const MEDIO_CUERPO = 0.4;
/** Del rótulo a la primera etiqueta. Si cuelga torcido, baja un poco más de lo que mide. */
const BAJO_EL_ROTULO = 14;

function medirZona(
  plato: Plato,
  medidas: typeof EN_ANCHA,
  seguro: number,
  finDelRotulo: number,
): Zona {
  const { ventana } = plato.mirador;
  const { ancho, alto, orilla, izquierda, derecha, hueco } = medidas;
  const [desde, hasta] = [ventana.x - ventana.ancho / 2, ventana.x + ventana.ancho / 2];
  // Junto al cuerpo si hay sitio; si no, pegadas al borde.
  const lejos = MEDIO_CUERPO * plato.metro() + hueco;
  const abajo = ventana.y + ventana.alto / 2 - 6;
  return {
    ancho,
    alto,
    izquierda: {
      borde: Math.max(desde + orilla + ancho, ventana.x - lejos),
      arriba: Math.max(seguro + izquierda, finDelRotulo + BAJO_EL_ROTULO),
      abajo,
    },
    derecha: {
      borde: Math.min(hasta - orilla - ancho, ventana.x + lejos),
      arriba: seguro + derecha,
      abajo,
    },
  };
}

type Props = {
  articulos: readonly Articulo[];
  /** Lo que hay encima de las de la izquierda. */
  rotulo: RefObject<HTMLElement | null>;
};

/** Lo que lleva puesto, con cada etiqueta atada a su prenda. Tocarla la enseña de cerca. */
export function Etiquetas({ articulos, rotulo }: Props) {
  const plato = useEnEscena((estado) => estado.plato);
  const medidas = useMedia(PANTALLA_ANCHA) ? EN_ANCHA : EN_ESTRECHA;
  const capa = useRef<HTMLDivElement>(null);
  const tendido = useRef<Tendido>(null);

  useEffect(() => {
    const elemento = capa.current;
    if (!plato || !elemento) return;
    tendido.current ??= new Tendido();
    const seguro = parseFloat(getComputedStyle(elemento).paddingTop) || 0;
    const partes = new Map(
      articulos.map(({ id }) => {
        const buscar = <T extends Element>(tipo: string) =>
          elemento.querySelector<T>(`${tipo}[data-de="${CSS.escape(id)}"]`)!;
        return [id, { etiqueta: buscar<HTMLElement>('button'), hilo: buscar<SVGGElement>('g') }];
      }),
    );
    let finDelRotulo = 0;
    const medirRotulo = () => {
      finDelRotulo = rotulo.current?.getBoundingClientRect().bottom ?? 0;
    };
    medirRotulo();
    const vigia = new ResizeObserver(() => {
      medirRotulo();
      plato.alCambiar();
    });
    if (rotulo.current) vigia.observe(rotulo.current);

    let antes = performance.now();
    const callar = plato.escuchar(() => {
      const ahora = performance.now();
      const segundos = Math.min(0.1, (ahora - antes) / 1000);
      antes = ahora;
      const atadas = articulos.flatMap((articulo) => {
        const hueco = huecoDe(articulo);
        const costuras = plato.costuras(hueco);
        if (!costuras) return [];
        const lado = LADO[hueco];
        return { id: articulo.id, lado, costura: costuras[lado === 'izquierda' ? 0 : 1] };
      });
      const zona = medirZona(plato, medidas, seguro, finDelRotulo);
      for (const { id, x, y, costura, trazo } of tendido.current!.avanzar(
        atadas,
        zona,
        segundos,
        plato.quieto,
      )) {
        const { etiqueta, hilo } = partes.get(id)!;
        etiqueta.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
        etiqueta.dataset.puesta = 'true';
        const [trazado, nudo] = hilo.children;
        trazado.setAttribute('d', trazo);
        nudo.setAttribute('cx', costura.x.toFixed(1));
        nudo.setAttribute('cy', costura.y.toFixed(1));
      }
    });
    return () => {
      callar();
      vigia.disconnect();
    };
  }, [plato, articulos, medidas, rotulo]);

  return (
    <div ref={capa} className={estilos.capa} style={{ '--ancho': `${medidas.ancho}px` }}>
      <svg aria-hidden="true">
        {articulos.map(({ id }) => (
          <g key={id} data-de={id}>
            <path />
            <circle r="3.2" />
          </g>
        ))}
      </svg>
      {articulos.map((articulo) => {
        const { id, name, category, colors } = articulo;
        return (
          <button
            key={id}
            type="button"
            className={estilos.etiqueta}
            data-de={id}
            data-lado={LADO[huecoDe(articulo)]}
            style={{ height: medidas.alto }}
            aria-label={`Ver de cerca: ${name}`}
            onClick={() => mirar(huecoDe(articulo))}
          >
            <span className={estilos.papel}>
              <AMedida
                texto={CATEGORIAS[category].uno}
                ancho={medidas.ancho - 30}
                cuerpo={medidas.ancho > 100 ? 20 : 14}
                minimo={9}
                maximo={medidas.ancho > 100 ? 24 : 17}
                lineas={1}
              />
              <span className={estilos.colores}>
                {colors.map((color) => (
                  <i key={color} style={{ background: COLORES[color].muestra }} />
                ))}
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
