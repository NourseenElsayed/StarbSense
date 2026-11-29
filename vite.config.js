import { defineConfig } from "vite";

export default defineConfig({
  // Existing static files are kept in /static and copied into /public at build time.
  publicDir: "static",
  build: {
    outDir: "public",
    emptyOutDir: true
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:5000",
        changeOrigin: true
      }
    }
  }
});
