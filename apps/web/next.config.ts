import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The site is plain files, written to out/, that any static host can serve.
  output: "export",
  // Each page is a folder with an index.html, so the host needs no rules for the addresses.
  trailingSlash: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
