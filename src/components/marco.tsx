import { usePathname } from 'expo-router';
import { useEffect, useLayoutEffect, useRef, type ReactNode } from 'react';

import { articulosDe } from '@/catalog/vestir';
import { useInicio } from '@/estado/inicio';
import { useVestidor } from '@/estado/vestidor';
import { PANTALLA_ANCHA, useMedia, useOscuro } from '@/hooks/use-media';
import { crearPapel, tonoDe } from '@/theme/papel';
import { enfocarTitulo } from '@/utils/foco';
import { Avisos } from './avisos';
import { Escenario } from './escenario';
import estilos from './marco.module.css';
import { Navegacion } from './navegacion';

/** Tiñe la barra de estado del móvil con lo que haya justo debajo. */
function useColorDelNavegador(color: string, oscuro: boolean) {
  useEffect(() => {
    document.body.style.backgroundColor = color;
    // El color puede ser una variable de CSS y la etiqueta necesita su valor.
    const sonda = document.createElement('i');
    sonda.style.color = color;
    document.body.append(sonda);
    const valor = getComputedStyle(sonda).color;
    sonda.remove();
    for (const etiqueta of document.querySelectorAll<HTMLMetaElement>('meta[name=theme-color]')) {
      etiqueta.content = valor;
    }
    // Con el mismo color, una variable vale otra cosa al cambiar entre claro y oscuro.
  }, [color, oscuro]);
}

/** Avatar, sección actual y navegación. La hoja de estilos decide el reparto según la sección. */
export function Marco({ children }: { children: ReactNode }) {
  const seccion = usePathname();
  const oscuro = useOscuro();
  const ancha = useMedia(PANTALLA_ANCHA);
  const listo = useInicio((estado) => estado.listo);
  const tono = useVestidor((estado) => tonoDe(articulosDe(estado.puesto).articulos));

  const hayAvatar = ancha || seccion === '/' || seccion === '/ropa';
  useColorDelNavegador(hayAvatar ? crearPapel(tono, oscuro).borde : 'var(--superficie)', oscuro);

  // El panel es el mismo para todas las secciones: cada una se abre desde arriba.
  const panel = useRef<HTMLElement>(null);
  const anterior = useRef(seccion);
  useLayoutEffect(() => {
    if (panel.current) panel.current.scrollTop = 0;
    // Si se ha llegado con un botón de la sección anterior, ya no existe.
    if (anterior.current !== seccion && document.activeElement === document.body) enfocarTitulo();
    anterior.current = seccion;
  }, [seccion]);

  const neutro = { '--ficha': crearPapel(null, oscuro).ficha };
  return (
    <div className={estilos.marco} data-seccion={seccion} style={neutro}>
      <Escenario />
      {/* Aquí, y no al final, para llegar a «Deshacer» con el teclado desde los botones del avatar. */}
      <Avisos />
      <Navegacion />
      {/* Lo que se eligiera antes de leer lo guardado se perdería. */}
      <main ref={panel} className={estilos.panel} inert={!listo}>
        {children}
      </main>
    </div>
  );
}
