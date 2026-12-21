import { Pressable, StyleSheet, Text } from 'react-native';

type Props = { texto: string; onPress: () => void };

export function Boton({ texto, onPress }: Props) {
  return (
    <Pressable
      role="button"
      onPress={onPress}
      style={({ pressed }) => [styles.boton, pressed && styles.pulsado]}
    >
      <Text style={styles.texto}>{texto}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  boton: {
    minHeight: 44,
    justifyContent: 'center',
    paddingHorizontal: 20,
    borderRadius: 22,
    backgroundColor: '#3b4256',
  },
  pulsado: { opacity: 0.7 },
  texto: { color: '#ffffff', fontSize: 16, fontWeight: '600' },
});
