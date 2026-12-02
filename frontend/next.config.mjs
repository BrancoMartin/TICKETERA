/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Development proxy: the browser calls same-origin `/v1/*` and Next forwards it to
  // the backend (in production Caddy does the same). Override the target with
  // API_PROXY_TARGET, e.g. `http://backend:8000` inside Docker.
  async rewrites() {
    const target = (process.env.API_PROXY_TARGET ?? "http://localhost:8000").replace(/\/$/, "");
    return [{ source: "/v1/:path*", destination: `${target}/v1/:path*` }];
  },
};

export default nextConfig;
