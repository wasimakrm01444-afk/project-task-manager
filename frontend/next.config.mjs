/** @type {import('next').NextConfig} */
const nextConfig = {
  experimental: {
    // Allow 10 MB files + multipart headers to reach the backend cleanly (backend enforces exact 10 MB -> 413).
    middlewareClientMaxBodySize: "15mb",
  },
  async rewrites() {
    const backendUrl = process.env.BACKEND_INTERNAL_URL || "http://backend:8000";
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
