/** @type {import('next').NextConfig} */
// STATIC_EXPORT=1 builds the static site for S3 + CloudFront (frontend/deploy_aws.sh).
const isStatic = process.env.STATIC_EXPORT === "1";

const nextConfig = {
  reactStrictMode: true,
  ...(isStatic
    ? { output: "export", trailingSlash: true, images: { unoptimized: true } }
    : { output: "standalone" }),
};

export default nextConfig;
