import { DarkTheme, DefaultTheme, Stack, ThemeProvider } from 'expo-router';
import { useColorScheme } from 'react-native';

export default function Layout() {
  const tema = useColorScheme() === 'dark' ? DarkTheme : DefaultTheme;

  return (
    <ThemeProvider value={tema}>
      <Stack screenOptions={{ headerShown: false }} />
    </ThemeProvider>
  );
}
