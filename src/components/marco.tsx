import { usePathname } from 'expo-router';
import { useEffect, useLayoutEffect, useRef, type ReactNode } from 'react';

import { articulosDe } from '@/catalog/vestir';
import { dejarDeMirar, useEscena } from '@/estado/escena';
import { useInicio } from '@/estado/inicio';
import { useVestidor } from '@/estado/vestidor';
import { useAmbiente } from '@/hooks/use-ambiente';
import { PANTALLA_ANCHA, useMedia, useOscuro } from '@/hooks/use-media';
import { useQuieto } from '@/hooks/use-quieto';
import { crearPapel, tonoDe } from '@/theme/papel';
import { crearTema, variablesDe } from '@/theme/tema';
import { enfocarTitulo } from '@/utils/foco';
import { Avisos } from './avisos';
import { Escenario } from './escenario';
import estilos from './marco.module.css';
import { Navegacion } from './navegacion';
import { seccionDe } from './secciones';

/** Tiñe la barra de estado del móvil con lo que haya justo debajo. */
function useColorDelNavegador(color: string) {
  useEffect(() => {
    document.body.style.backgroundColor = color;
    for (const etiqueta of document.querySelectorAll<HTMLMetaElement>('meta[name=theme-color]')) {
      etiqueta.content = color;
    }
  }, [color]);
}

/** Avatar, sección actual y navegación. La hoja de estilos decide el reparto según la sección. */
export function Marco({ children }: { children: ReactNode }) {
  const ruta = usePathname();
  const { reparto, principal } = seccionDe(ruta);
  const oscuro = useOscuro();
  const quieto = useQuieto();
  const ancha = useMedia(PANTALLA_ANCHA);
  const listo = useInicio((estado) => estado.listo);
  const margenes = useEscena((estado) => estado.margenes);
  const tono = useVestidor((estado) => tonoDe(articulosDe(estado.puesto).articulos));
  const ambiente = useAmbiente();

  const tema = crearTema(ambiente, oscuro, tono);
  const fondo = ambiente.id === 'estudio' ? crearPapel(tono, oscuro).borde : ambiente.fondo;
  const oculto = reparto === 'pagina' && !ancha;
  useColorDelNavegador(oculto ? tema.superficie : fondo);

  // El panel es el mismo para todas las secciones: cada una se abre desde arriba.
  const panel = useRef<HTMLElement>(null);
  const anterior = useRef(ruta);
  useLayoutEffect(() => {
    if (panel.current) panel.current.scrollTop = 0;
    if (anterior.current === ruta) return;
    anterior.current = ruta;
    dejarDeMirar();
    // Si se ha llegado con un botón de la sección anterior, ya no existe.
    if (document.activeElement === document.body) enfocarTitulo();
  }, [ruta]);

  return (
    <div
      className={estilos.marco}
      data-reparto={reparto}
      data-luz={tema.luz}
      data-quieto={quieto}
      style={{
        ...variablesDe(tema),
        background: fondo,
        '--tapa-abajo': `${margenes.abajo}px`,
        '--tapa-derecha': `${margenes.derecha}px`,
      }}
    >
      <Escenario oculto={oculto} conMandos={ruta === '/' || (principal !== undefined && ancha)} />
      {/* Aquí, y no al final, para llegar a «Deshacer» con el teclado desde los botones del avatar. */}
      <Avisos />
      {principal !== undefined && <Navegacion />}
      {/* Lo que se eligiera antes de leer lo guardado se perdería. */}
      <main ref={panel} className={estilos.seccion} inert={!listo}>
        {children}
      </main>
    </div>
  );
}
