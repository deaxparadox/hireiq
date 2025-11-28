import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Move the dev indicator to top-right so it doesn't block the sidebar
  devIndicators: {
    position: 'top-right',
  },
};

export default nextConfig;
