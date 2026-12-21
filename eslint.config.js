const { defineConfig, globalIgnores } = require('eslint/config');
const expoConfig = require('eslint-config-expo/flat');

module.exports = defineConfig([
  globalIgnores(['dist/**', 'coverage/**', 'privado/**', '.expo/**']),
  expoConfig,
  {
    // Los elementos de React Three Fiber usan propiedades de three.js, no de HTML.
    files: ['src/viewer/**/*.tsx'],
    rules: { 'react/no-unknown-property': 'off' },
  },
]);
