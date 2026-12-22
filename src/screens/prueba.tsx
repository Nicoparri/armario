import { useTheme } from 'expo-router';
import { useRef } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { Boton } from '@/components/boton';
import { useServiceWorker, type EstadoOffline } from '@/pwa/use-service-worker';
import { rutaPublica } from '@/utils/ruta-publica';
import { useArchivoImportado } from '@/viewer/use-archivo-importado';
import { Visor } from '@/viewer/visor';

const TEXTO_OFFLINE: Record<EstadoOffline, string> = {
  'no-disponible': 'Uso sin conexión no disponible aquí',
  descargando: 'Descargando para usar sin conexión…',
  lista: 'Lista para usar sin conexión',
  error: 'No se ha podido preparar el uso sin conexión',
};

/** Pantalla provisional de la tarea T2. La sustituye el vestidor en T6. */
export function Prueba() {
  const { colors } = useTheme();
  const { estado, actualizar } = useServiceWorker();
  const { importado, cargando, error, importar, quitar } = useArchivoImportado();
  const selector = useRef<HTMLInputElement>(null);
  const color = { color: colors.text };

  return (
    <View style={styles.pantalla}>
      <Text role="heading" style={[styles.titulo, color]}>
        Armario
      </Text>
      <Text role="status" style={color}>
        {TEXTO_OFFLINE[estado]}
      </Text>
      {actualizar && <Boton texto="Hay una versión nueva: actualizar" onPress={actualizar} />}

      {cargando ? (
        <View style={styles.hueco} />
      ) : (
        <Visor
          modelo={importado?.url ?? rutaPublica('models/ejemplo.glb')}
          colorTexto={colors.text}
          colorFondo={colors.background}
        />
      )}

      <Text style={color}>{importado ? `Importado: ${importado.nombre}` : 'Modelo de ejemplo'}</Text>
      {error && (
        <Text role="alert" style={color}>
          {error}
        </Text>
      )}
      <View style={styles.acciones}>
        <Boton texto="Importar archivo" onPress={() => selector.current?.click()} />
        {importado && <Boton texto="Quitar" onPress={quitar} />}
      </View>
      {/* Sin `accept`: iOS puede dejar los .glb en gris. El archivo se valida al abrirlo. */}
      <input
        ref={selector}
        type="file"
        hidden
        aria-label="Archivo GLB"
        onChange={(evento) => {
          const archivo = evento.target.files?.[0];
          evento.target.value = '';
          if (archivo) importar(archivo);
        }}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  pantalla: { flex: 1, alignItems: 'center', gap: 8, paddingVertical: 16 },
  titulo: { fontSize: 28, fontWeight: '600' },
  hueco: { flex: 1 },
  acciones: { flexDirection: 'row', gap: 12 },
});
