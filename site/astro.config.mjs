import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://ttc-delay-pulse.vercel.app",
  trailingSlash: "never",
  build: { format: "file" },
  compressHTML: true, // keep the space between words and links
  devToolbar: { enabled: false },
});
