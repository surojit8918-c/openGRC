// The browser only talks to Next.js. Next forwards /api/* to Django,
// so cookies are same-origin and no CORS setup is needed.
const backend = process.env.BACKEND_URL || "http://localhost:8000";

export default {
  skipTrailingSlashRedirect: true, // Django URLs end with "/"
  eslint: { ignoreDuringBuilds: true },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};
