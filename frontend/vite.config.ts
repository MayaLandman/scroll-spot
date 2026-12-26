/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

import { OFFLINE_PLACES } from "./src/api/offline.ts";

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg", "apple-touch-icon.png"],
      manifest: {
        name: "ScrollSpot",
        short_name: "ScrollSpot",
        description: "From a TikTok or Instagram recommendation video to a Google Maps list.",
        lang: "he",
        dir: "rtl",
        start_url: "/",
        display: "standalone",
        background_color: "#faf8f4",
        theme_color: "#faf8f4",
        icons: [
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
        // Android: "Share" on a TikTok or Instagram video, pick ScrollSpot, done.
        share_target: {
          action: "/share",
          method: "GET",
          params: { title: "title", text: "text", url: "url" },
        },
      },
      workbox: {
        navigateFallbackDenylist: [/^\/api\//, /^\/docs/, /^\/metrics/],
        runtimeCaching: [
          {
            // The saved places, for opening the app offline. No network timeout: with
            // one, a slow answer (the server busy right after a save) was swapped for the
            // copy from before the save, and a new place didn't show until reloaded.
            urlPattern: ({ url }) => url.pathname === "/api/places",
            handler: "NetworkFirst",
            options: { cacheName: OFFLINE_PLACES },
          },
        ],
      },
    }),
  ],
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
  build: {
    outDir: "dist",
    chunkSizeWarningLimit: 1200,
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
