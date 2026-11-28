import fs from 'node:fs';
import path from 'node:path';
import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

interface RawAppConfig {
  brand: {
    name: string;
    metaTitleTemplate: string;
    metaDescriptionTemplate: string;
  };
}

function loadAppConfigFromRoot(): RawAppConfig {
  const cfgPath = path.resolve(__dirname, '../config/appConfig.json');
  return JSON.parse(fs.readFileSync(cfgPath, 'utf-8')) as RawAppConfig;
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
  plugins: [react(), tailwindcss(), injectAppConfigMeta()],
  resolve: {
    alias: {
      '@config': path.resolve(__dirname, '../config'),
    },
  },
  server: {
    port: 5173,
    fs: {
      allow: ['..'],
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
