import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

export default defineConfig(({ mode }) => ({
  base: './',
  plugins: [
    react(),
    mode === 'standalone' && {
      name: 'local-python',
      generateBundle() {
        for (const name of [
          'pyodide.mjs',
          'pyodide.asm.mjs',
          'pyodide.asm.wasm',
          'pyodide-lock.json',
          'python_stdlib.zip',
        ]) {
          this.emitFile({
            type: 'asset',
            fileName: 'python/' + name,
            source: readFileSync(resolve('node_modules/pyodide', name)),
          })
        }
        const modules = [
          '__init__',
          'cards',
          'world',
          'network',
          'production',
          'wildlife',
          'rival',
          'game',
          'backup',
          'session',
        ].map((name) => [name + '.py', readFileSync('../ordiva/' + name + '.py', 'utf8')])
        this.emitFile({
          type: 'asset',
          fileName: 'python/source.json',
          source: JSON.stringify(Object.fromEntries(modules)),
        })
        this.emitFile({
          type: 'asset',
          fileName: 'python/worker.js',
          source: readFileSync('src/worker.js'),
        })
      },
    },
  ],
  build: { outDir: mode === 'standalone' ? 'dist-web' : 'dist', assetsInlineLimit: 1000 },
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:3717',
        changeOrigin: true,
        configure(proxy) {
          proxy.on('proxyReq', (req, incoming) => {
            if (incoming.headers.origin === 'http://' + incoming.headers.host)
              req.setHeader('Origin', 'http://127.0.0.1:3717')
          })
        },
      },
    },
  },
}))
