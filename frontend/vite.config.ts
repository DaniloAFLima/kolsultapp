import fs from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const FRONTEND_ROOT = fileURLToPath(new URL('.', import.meta.url));
const REPO_ROOT = fileURLToPath(new URL('..', import.meta.url));
const CONFIG_DIR = fileURLToPath(new URL('../config', import.meta.url));
const APP_CONFIG_PATH = fileURLToPath(new URL('../config/appConfig.json', import.meta.url));

interface RawAppConfig {
  brand: {
    name: string;
    metaTitleTemplate: string;
    metaDescriptionTemplate: string;
  };
}

function loadAppConfigFromRoot(): RawAppConfig {
  return JSON.parse(fs.readFileSync(APP_CONFIG_PATH, 'utf-8')) as RawAppConfig;
}

function injectAppConfigMeta(): Plugin {
  return {
    name: 'inject-app-config-meta',
    transformIndexHtml(html: string) {
      const cfg = loadAppConfigFromRoot();
      const title = cfg.brand.metaTitleTemplate.replace('{brandName}', cfg.brand.name);
      const desc = cfg.brand.metaDescriptionTemplate.replace('{brandName}', cfg.brand.name);
      return html
        .replace(/__META_TITLE__/g, title)
        .replace(/__META_DESCRIPTION__/g, desc);
    },
  };
}

export default defineConfig({
  root: FRONTEND_ROOT,
  plugins: [react(), tailwindcss(), injectAppConfigMeta()],
  resolve: {
    alias: {
      '@config': CONFIG_DIR,
    },
  },
  server: {
    port: 5173,
    fs: {
      allow: [REPO_ROOT, '..'],
    },
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
});
