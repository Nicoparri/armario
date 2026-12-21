import { useTheme } from 'expo-router';
import { StyleSheet, Text, View } from 'react-native';

export default function Inicio() {
  const { colors } = useTheme();

  return (
    <View style={styles.pantalla}>
      <Text role="heading" style={[styles.titulo, { color: colors.text }]}>
        Armario
      </Text>
      <Text style={{ color: colors.text }}>En construcción</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  pantalla: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
  },
  titulo: {
    fontSize: 28,
    fontWeight: '600',
  },
});
