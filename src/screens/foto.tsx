import { useEffect, useLayoutEffect, useRef, useState } from 'react';

import { llevaPuesto } from '@/catalog/vestir';
import { Boton, BotonIcono } from '@/components/boton';
import { Dialogo } from '@/components/dialogo';
import { avisar } from '@/estado/avisos';
import { tapar, useEscena } from '@/estado/escena';
import { useOutfits } from '@/estado/outfits';
import { guardarPortada } from '@/estado/portadas';
import { firmaActual } from '@/estado/retratos';
import { useVestidor } from '@/estado/vestidor';
import { useTarea } from '@/hooks/use-tarea';
import { useTitulo } from '@/hooks/use-titulo';
import { instaladaEnIOS } from '@/pwa/instalada';
import { compartir, descargar, sePuedeCompartir } from '@/utils/archivos';
import { volver } from '@/utils/volver';
import { platoActual, useEnEscena } from '@/viewer/en-escena';
import type { Pose } from '@/viewer/movimiento/posturas';
import { SIN_MARGENES } from '@/viewer/orbita';
import estilos from './foto.module.css';

const POSES: { pose: Pose | null; nombre: string }[] = [
  { pose: null, nombre: 'A su aire' },
  { pose: 'natural', nombre: 'Natural' },
  { pose: 'firme', nombre: 'Firme' },
  { pose: 'paso', nombre: 'Un paso' },
  { pose: 'distraido', nombre: 'Distraído' },
  { pose: 'saludo', nombre: 'Saludo' },
];

/** Los tamaños que admiten sin recortar las redes sociales, en píxeles. */
const FORMATOS = [
  { nombre: '4:5', ancho: 1080, alto: 1350 },
  { nombre: '9:16', ancho: 1080, alto: 1920 },
  { nombre: '1:1', ancho: 1080, alto: 1080 },
];

type Hecha = { archivo: File; url: string };

/** Con el día y la hora de aquí: `armario-2026-01-31-184502.jpg`. */
export const nombreDeFoto = (momento: Date) =>
  `armario-${momento.toLocaleString('sv-SE').replace(' ', '-').replaceAll(':', '')}.jpg`;

/** Lo que se ve por el cuadro es justo lo que sale en la foto: el resto cuenta como tapado. */
function useCuadro(formato: (typeof FORMATOS)[number]) {
  const cuadro = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const elemento = cuadro.current;
    if (!elemento) return;
    const medir = () => {
      const { left, right, top, bottom } = elemento.getBoundingClientRect();
      const { innerWidth: ancho, innerHeight: alto } = window;
      tapar({ arriba: top, derecha: ancho - right, abajo: alto - bottom, izquierda: left });
    };
    medir();
    const vigia = new ResizeObserver(medir);
    vigia.observe(elemento);
    window.addEventListener('resize', medir);
    return () => {
      vigia.disconnect();
      window.removeEventListener('resize', medir);
    };
  }, [formato]);
  useLayoutEffect(() => () => tapar(SIN_MARGENES), []);
  return cuadro;
}

export function Foto() {
  useTitulo('Foto');
  const [formato, setFormato] = useState(FORMATOS[0]);
  const [hechas, setHechas] = useState(0);
  const [foto, setFoto] = useState<Hecha | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const pose = useEscena((estado) => estado.pose);
  const plato = useEnEscena((estado) => estado.plato);
  const cuadro = useCuadro(formato);

  useEffect(() => () => useEscena.setState({ pose: null }), []);
  useEffect(() => () => URL.revokeObjectURL(foto?.url ?? ''), [foto]);

  async function disparar() {
    setHechas((n) => n + 1);
    setOcupado(true);
    try {
      const imagen = await platoActual()!.fotografiar(formato);
      const archivo = new File([imagen], nombreDeFoto(new Date()), { type: imagen.type });
      setFoto({ archivo, url: URL.createObjectURL(archivo) });
    } catch {
      avisar('No se ha podido hacer la foto.');
    }
    setOcupado(false);
  }

  return (
    <>
      <div className={estilos.libre}>
        <div
          ref={cuadro}
          className={estilos.cuadro}
          style={{ '--forma': `${formato.ancho / formato.alto}` }}
        />
        {hechas > 0 && <div key={hechas} className={estilos.destello} />}
      </div>

      <div className={estilos.mandos}>
        <h1 tabIndex={-1}>Foto</h1>
        <div className={estilos.poses} role="group" aria-label="Pose">
          {POSES.map(({ pose: esta, nombre }) => (
            <button
              key={nombre}
              type="button"
              aria-pressed={pose === esta}
              onClick={() => useEscena.setState({ pose: esta })}
            >
              {nombre}
            </button>
          ))}
        </div>
        <div className={estilos.disparo}>
          <BotonIcono flota icono="cerrar" etiqueta="Cerrar" onClick={volver} />
          <button
            type="button"
            className={estilos.disparador}
            aria-label="Hacer la foto"
            title="Hacer la foto"
            aria-disabled={ocupado || !plato || undefined}
            onClick={() => {
              if (!ocupado && plato) disparar();
            }}
          />
          <div className={estilos.formatos} role="group" aria-label="Forma de la foto">
            {FORMATOS.map((este) => (
              <button
                key={este.nombre}
                type="button"
                aria-pressed={este === formato}
                onClick={() => setFormato(este)}
              >
                {este.nombre}
              </button>
            ))}
          </div>
        </div>
      </div>

      {foto && <Revelada {...foto} alCerrar={() => setFoto(null)} />}
    </>
  );
}

function Revelada({ archivo, url, alCerrar }: Hecha & { alCerrar: () => void }) {
  const { puesto, outfitId } = useVestidor();
  const outfit = useOutfits(({ outfits }) => outfits.find(({ id }) => id === outfitId));
  const suyo = outfit && llevaPuesto(puesto, outfit.articulos) ? outfit : null;
  const { hacer, ocupado, error } = useTarea(alCerrar);
  const [caducado, setCaducado] = useState(false);

  return (
    <Dialogo
      titulo="Tu foto"
      alCerrar={alCerrar}
      error={error ?? (caducado ? 'Vuelve a tocar Compartir.' : null)}
    >
      <img className={estilos.revelada} src={url} alt="El avatar con lo que lleva puesto" />
      <div className={estilos.acciones}>
        {sePuedeCompartir(archivo) && (
          <Boton
            tipo="principal"
            icono="compartir"
            onClick={() => {
              setCaducado(false);
              compartir(archivo, () => setCaducado(true));
            }}
          >
            Compartir
          </Boton>
        )}
        {/* En la app instalada en el iPhone una descarga no llega a Fotos: el menú Compartir, sí. */}
        {!(instaladaEnIOS() && sePuedeCompartir(archivo)) && (
          <Boton icono="descargar" onClick={() => descargar(archivo)}>
            Descargar
          </Boton>
        )}
        {suyo && (
          <Boton
            ocupado={ocupado}
            onClick={() =>
              hacer(
                () => guardarPortada(suyo.id, archivo, firmaActual(suyo), true),
                `Es la portada de «${suyo.nombre}»`,
              )
            }
          >
            Usar de portada
          </Boton>
        )}
      </div>
    </Dialogo>
  );
}
