// https://docs.expo.dev/guides/customizing-metro/
const path = require('path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);
// Screens made for one particular extension live in src/addons. EXPO_PUBLIC_EDITION=public builds the base app, without them:
// the list of add-ons is swapped for an empty one, so none of their code is in the bundle.
if (process.env.EXPO_PUBLIC_EDITION === 'public') {
  const usual = config.resolver.resolveRequest;
  config.resolver.resolveRequest = (context, name, platform) =>
    /(^|\/)addons\/list$/.test(name)
      ? { type: 'sourceFile', filePath: path.join(__dirname, 'src/addons/none.ts') }
      : (usual ?? context.resolveRequest)(context, name, platform);
}
module.exports = config;
