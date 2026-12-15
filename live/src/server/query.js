import { takeBudget } from "./budget.js";
import { trafficTarget } from "../traffic.js";
import { resolveTraffic } from "../sources.js";

// Both HTTP and MCP queries apply the same URL normalization and server-only keys.
export async function queryTraffic(env, request, url, scope) {
  const target = trafficTarget(url);
  await takeBudget(env.DB, request, "query");
  return resolveTraffic(env.DB, target, new URL(request.url).hostname, {
    scope,
    similarwebKey: env.SIMILARWEB_API_KEY,
    config: {
      baiduToken: env.BAIDU_TONGJI_TOKEN,
      baiduHost: env.BAIDU_PUBLIC_HOST,
      baiduSiteId: env.BAIDU_SITE_ID,
      radarToken: env.CLOUDFLARE_RADAR_TOKEN,
      cruxKey: env.CRUX_API_KEY,
      pageSpeedKey: env.PAGESPEED_API_KEY,
      githubToken: env.GITHUB_PUBLIC_READ_TOKEN,
    },
  });
}
