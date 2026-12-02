import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  turbopack: {
    // Pin the root to this folder. Without it, Next infers the root from the nearest
    // lockfile and can pick one in a parent directory (a stray ~/package-lock.json made it
    // the whole user profile): Turbopack then watches that tree, and Tailwind's automatic
    // source scan ran from it until the CSS workers ran out of memory and respawned in a loop.
    root: path.join(__dirname),
  },
};

export default nextConfig;
