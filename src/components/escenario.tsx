import { useMemo, useState } from 'react';

import { buscarArticulo, CATALOGO } from '@/catalog/catalogo';
import type { Articulo } from '@/catalog/tipos';
import { articulosDe, huecoDe, nodosOcultos } from '@/catalog/vestir';
import { avisar } from '@/estado/avisos';
import { useCabeza } from '@/estado/cabeza';
import { useInicio } from '@/estado/inicio';
import { ofrecerVolver, quitar, quitarTodo, useVestidor } from '@/estado/vestidor';
import { useMedia, useOscuro } from '@/hooks/use-media';
import { crearPapel, tonoDe } from '@/theme/papel';
import { rutaPublica } from '@/utils/ruta-publica';
import { ANCLAS, MANIQUI, type Avatar } from '@/viewer/avatar';
import { Visor } from '@/viewer/visor';
import { BotonIcono } from './boton';
import estilos from './escenario.module.css';

const MODELOS = CATALOGO.map(({ model }) => rutaPublica(model));

function describirAvatar(articulos: readonly Articulo[], cabeza: string | null): Avatar {
  return {
    maniqui: MANIQUI,
    cabeza,
    ocultos: nodosOcultos(articulos),
    piezas: articulos.map((articulo) => ({
      id: articulo.id,
      modelo: rutaPublica(articulo.model),
      ancla: (ANCLAS as Partial<typeof ANCLAS & Record<string, undefined>>)[huecoDe(articulo)],
      ocultos: nodosOcultos(articulos, articulo),
    })),
  };
}

/** Lo que no se ha podido cargar se quita: si no, saldría como puesto sin estarlo. */
function retirarFallos(ids: string[]) {
  const nombres = ids.map((id) => buscarArticulo(id)?.name ?? 'tu cabeza');
  const texto = `No se ha podido cargar: ${nombres.join(', ')}.`;
  if (!ids.some(buscarArticulo)) {
    avisar(texto);
    return;
  }
  const anterior = useVestidor.getState();
  quitar(ids);
  ofrecerVolver(anterior, texto, 'Reintentar');
}

function desvestir() {
  const anterior = useVestidor.getState();
  quitarTodo();
  ofrecerVolver(anterior, 'Avatar sin ropa', 'Deshacer');
}

/** El avatar vestido, siempre montado: cambiar de sección no vuelve a cargarlo. */
export function Escenario() {
  const listo = useInicio((estado) => estado.listo);
  const puesto = useVestidor((estado) => estado.puesto);
  const cabeza = useCabeza((estado) => estado.cabeza?.url ?? null);
  const oscuro = useOscuro();
  const sinMovimiento = useMedia('(prefers-reduced-motion: reduce)');
  const [reinicios, setReinicios] = useState(0);

  const articulos = useMemo(() => articulosDe(puesto).articulos, [puesto]);
  const avatar = useMemo(() => describirAvatar(articulos, cabeza), [articulos, cabeza]);
  const tono = tonoDe(articulos);
  const papel = useMemo(() => crearPapel(tono, oscuro), [tono, oscuro]);
  const ropa = articulos.map(({ name }) => name).join(', ') || 'nada, solo la ropa interior';

  return (
    <section className={estilos.escenario} aria-label="Avatar" style={{ background: papel.borde }}>
      {listo ? (
        <Visor
          avatar={avatar}
          papel={papel}
          etiqueta="Vista del avatar. Flechas para girar, más y menos para acercar, cero para volver al frente."
          reinicios={reinicios}
          sinMovimiento={sinMovimiento}
          siguientes={MODELOS}
          alFallar={retirarFallos}
        />
      ) : (
        <p className={estilos.espera} role="status">
          Preparando el avatar…
        </p>
      )}
      <p className="solo-lectores" role="status">
        Lleva puesto: {ropa}.
      </p>
      <div className={estilos.controles}>
        <BotonIcono icono="frente" etiqueta="Vista inicial" onClick={() => setReinicios((n) => n + 1)} />
        {articulos.length > 0 && (
          <BotonIcono
            icono="percha"
            etiqueta="Quitar toda la ropa"
            onClick={({ currentTarget }) => {
              // Este botón desaparece: el foco pasa al de al lado.
              (currentTarget.previousElementSibling as HTMLElement).focus();
              desvestir();
            }}
          />
        )}
      </div>
    </section>
  );
}
