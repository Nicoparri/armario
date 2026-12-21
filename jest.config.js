const base = require('jest-expo/web/jest-preset');

// `three` solo se distribuye como módulo ES: se usa esa versión y se transpila.
module.exports = {
  ...base,
  moduleNameMapper: {
    ...base.moduleNameMapper,
    '^three$': '<rootDir>/node_modules/three/build/three.module.js',
  },
  transformIgnorePatterns: base.transformIgnorePatterns.map((patron) =>
    patron.replace('(?!(.pnpm|', '(?!(.pnpm|three/|'),
  ),
};
