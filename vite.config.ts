import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  return {
    base: env.VITE_BASE || "/",
    build: {
      outDir: "dist",
      sourcemap: false,
      rollupOptions: { input: { bont: "index.html", oort: "oort/index.html" } }
    }
  };
});
