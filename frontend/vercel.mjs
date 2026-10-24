const backendOrigin = process.env.BACKEND_ORIGIN;

if (!backendOrigin) {
  throw new Error('Set BACKEND_ORIGIN to the HTTPS origin of the Django Vercel project.');
}

const backendUrl = new URL(backendOrigin);
if (backendUrl.protocol !== 'https:' || backendUrl.username || backendUrl.password ||
    backendUrl.pathname !== '/' || backendUrl.search || backendUrl.hash) {
  throw new Error('BACKEND_ORIGIN must be an HTTPS origin without a path or credentials.');
}

const origin = backendUrl.origin;

export const config = {
  rewrites: [
    { source: '/api/:path*', destination: `${origin}/api/:path*` },
    { source: '/admin/:path*', destination: `${origin}/admin/:path*` },
    { source: '/static/:path*', destination: `${origin}/static/:path*` },
    { source: '/(.*)', destination: '/index.html' },
  ],
};
