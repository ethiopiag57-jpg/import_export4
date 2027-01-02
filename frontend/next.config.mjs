/** @type {import('next').NextConfig} */
const backendOrigin = process.env.BACKEND_ORIGIN || "https://import-export4-5.onrender.com";

const nextConfig = {
  compress: true,
  poweredByHeader: false,
  reactStrictMode: true,
  images: { unoptimized: true },
  experimental: {
    optimizePackageImports: ["lucide-react"],
  },
  async rewrites() {
    return [
      {
        source: "/api/v1/:path*",
        destination: `${backendOrigin}/api/v1/:path*`,
      },
    ];
  },
};

export default nextConfig;
