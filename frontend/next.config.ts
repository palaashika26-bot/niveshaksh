import type { NextConfig } from "next";

const apiOrigin = process.env.BACKEND_API_ORIGIN ||
  (process.env.NODE_ENV === "development" ? "http://127.0.0.1:8000" : "");

const nextConfig: NextConfig = {
  poweredByHeader: false,
  cacheComponents: true,
  partialPrefetching: true,
  async rewrites() {
    if (!apiOrigin) return [];
    const url = new URL(apiOrigin);
    if (!["http:", "https:"].includes(url.protocol) || url.origin !== apiOrigin.replace(/\/$/, "")) {
      throw new Error("BACKEND_API_ORIGIN must be an HTTP(S) origin.");
    }
    return [{ source: "/api/v1/:path*", destination: `${url.origin}/api/v1/:path*` }];
  },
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
