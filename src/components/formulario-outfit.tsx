import { useEffect, useId, useRef, useState, type ReactNode } from 'react';

import { AMBIENTES } from '@/ambientes/ambientes';
import { limpiarEtiquetas } from '@/db/etiquetas';
import { limpiarNombre, LARGO_NOMBRE, type Outfit } from '@/db/outfits';
import { AMedida } from './a-medida';
import { CampoEtiquetas } from './campo-etiquetas';
import estilos from './formulario.module.css';
import { Icono } from './icono';

export type DatosOutfit = Pick<Outfit, 'nombre' | 'favorito' | 'etiquetas' | 'ambiente'>;

type Props = {
  inicial?: Partial<DatosOutfit>;
  /** Recibe el nombre limpio; nunca vacío. */
  alEnviar: (datos: DatosOutfit) => void;
  /** Los botones. */
  children: ReactNode;
};

/** Cómo se llama un outfit y cómo se ordena. Con escribir el nombre basta. */
export function FormularioOutfit({ inicial = {}, alEnviar, children }: Props) {
  const [nombre, setNombre] = useState(inicial.nombre ?? '');
  const [favorito, setFavorito] = useState(inicial.favorito ?? false);
  const [etiquetas, setEtiquetas] = useState(inicial.etiquetas ?? []);
  const [pendiente, setPendiente] = useState('');
  const [ambiente, setAmbiente] = useState(inicial.ambiente ?? null);
  const [falta, setFalta] = useState(false);
  const id = useId();
  const campo = useRef<HTMLInputElement>(null);

  // `autoFocus` llega antes de que se abra el diálogo, que entonces enfoca su primer botón.
  useEffect(() => {
    campo.current?.focus();
  }, []);

  return (
    <form
      className={estilos.formulario}
      noValidate
      onSubmit={(evento) => {
        evento.preventDefault();
        const limpio = limpiarNombre(nombre);
        setFalta(!limpio);
        if (!limpio) return;
        const todas = limpiarEtiquetas([...etiquetas, pendiente]);
        alEnviar({ nombre: limpio, favorito, etiquetas: todas, ambiente });
      }}
    >
      <div className={estilos.muestra} aria-hidden="true">
        <AMedida texto={limpiarNombre(nombre) || 'Sin nombre'} ancho={236} cuerpo={34} minimo={13} maximo={52} />
      </div>

      <div className={estilos.campo}>
        <label htmlFor={`${id}-nombre`}>Nombre</label>
        <div className={estilos.conBoton}>
          <input
            ref={campo}
            id={`${id}-nombre`}
            value={nombre}
            maxLength={LARGO_NOMBRE}
            placeholder="Domingo de lluvia"
            autoComplete="off"
            enterKeyHint="done"
            aria-invalid={falta}
            aria-describedby={falta ? `${id}-error` : undefined}
            onFocus={(evento) => evento.currentTarget.select()}
            onChange={(evento) => {
              setNombre(evento.target.value);
              setFalta(false);
            }}
          />
          <button
            type="button"
            className={estilos.favorito}
            aria-pressed={favorito}
            aria-label="Favorito"
            title="Favorito"
            onClick={() => setFavorito(!favorito)}
          >
            <Icono nombre="favorito" relleno={favorito} />
          </button>
        </div>
        {falta && (
          <p id={`${id}-error`} role="alert">
            Escribe un nombre para reconocerlo después.
          </p>
        )}
      </div>

      <CampoEtiquetas
        etiquetas={etiquetas}
        alCambiar={setEtiquetas}
        pendiente={pendiente}
        alEscribir={setPendiente}
      />

      <div className={estilos.campo}>
        <label htmlFor={`${id}-sitio`}>Al ponértelo, el avatar estará en</label>
        <select
          id={`${id}-sitio`}
          value={ambiente ?? ''}
          onChange={({ target }) => setAmbiente(target.value || null)}
        >
          <option value="">El sitio que haya puesto</option>
          {AMBIENTES.map((sitio) => (
            <option key={sitio.id} value={sitio.id}>
              {sitio.nombre}
            </option>
          ))}
        </select>
      </div>

      {children}
    </form>
  );
}
