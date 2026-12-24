import type { ReactNode } from 'react';

import { AjustesCabeza } from '@/components/ajustes-cabeza';
import { AjustesCopia } from '@/components/ajustes-copia';
import { AjustesMovimiento } from '@/components/ajustes-movimiento';
import { Boton } from '@/components/boton';
import { Icono } from '@/components/icono';
import { Panel } from '@/components/panel';
import { useMedia } from '@/hooks/use-media';
import { useTitulo } from '@/hooks/use-titulo';
import { instaladaEnIOS, MODO_INSTALADA } from '@/pwa/instalada';
import { descargar, usePwa, type EstadoOffline } from '@/pwa/pwa';
import app from '../../app.json';
import estilos from './ajustes.module.css';

const OFFLINE: Record<EstadoOffline, string> = {
  'no-disponible': 'El uso sin conexión no está disponible aquí.',
  descargando: 'Descargando para usar sin conexión…',
  lista: 'Lista para usar sin conexión',
  error: 'No se ha podido descargar para usar sin conexión.',
};

export function Ajustes() {
  useTitulo('Ajustes');
  const { offline, actualizar } = usePwa();
  const instalada = useMedia(MODO_INSTALADA) || instaladaEnIOS();

  return (
    <Panel reparto="pagina">
      <div className={estilos.pantalla}>
        <h1 tabIndex={-1}>Ajustes</h1>

        <Apartado titulo="Tu cabeza">
          <AjustesCabeza />
        </Apartado>

        <Apartado titulo="Movimiento">
          <AjustesMovimiento />
        </Apartado>

        <Apartado titulo="Copia de seguridad">
          <AjustesCopia />
        </Apartado>

        {!instalada && (
          <Apartado titulo="Añadir a la pantalla de inicio">
            <p>En el iPhone, con esta página abierta en Safari:</p>
            <ol className={estilos.pasos}>
              <li>
                <span>
                  Toca <Icono nombre="compartir" /> Compartir. Si no lo ves, está dentro del menú de los
                  tres puntos.
                </span>
              </li>
              <li>
                <span>Elige «Añadir a pantalla de inicio».</span>
              </li>
              <li>
                <span>Toca «Añadir» y ábrela desde el icono nuevo.</span>
              </li>
            </ol>
            <p>
              Hazlo antes de importar tu cabeza: la app instalada empieza vacía, porque no comparte
              datos con Safari.
            </p>
          </Apartado>
        )}

        <Apartado titulo="Esta app">
          <p role="status" className={estilos.offline} data-estado={offline}>
            {OFFLINE[offline]}
          </p>
          {offline === 'error' && <Boton onClick={descargar}>Reintentar</Boton>}
          <p>
            Versión {app.expo.version}. Tus outfits y tu cabeza se quedan en este dispositivo: no hay
            cuentas ni servidor.
          </p>
          {actualizar && (
            <Boton tipo="principal" onClick={actualizar}>
              Actualizar a la versión nueva
            </Boton>
          )}
        </Apartado>
      </div>
    </Panel>
  );
}

function Apartado({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section className={estilos.apartado}>
      <h2>{titulo}</h2>
      {children}
    </section>
  );
}
