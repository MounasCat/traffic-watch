// Render with Noto Sans CJK SC and Inkscape. The repository ships the JPEG
// so a normal Worker build doesn't depend on graphics software or local fonts.
import sample from "../live/src/showcase/sample.json" with { type: "json" };

const day = sample.views.slice(-24);
const total = day.reduce((a, b) => a + b, 0).toLocaleString("en-US");
const date = sample.wikiUTC.split(" – ").at(-1);
const points = day.map((pv, hour) => [
  70 + 46 * hour,
  538 - Math.round(pv / 2450),
]);
const path = points.map(([x, y], i) => (i ? "L" : "M") + x + " " + y).join(" ");
const peak = points[day.indexOf(Math.max(...day))];

console.log(`<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630">
<defs>
  <radialGradient id="sky" cx="83%" cy="0%" r="103%">
    <stop stop-color="#144898"/><stop offset=".55" stop-color="#0b2147"/><stop offset="1" stop-color="#071327"/>
  </radialGradient>
  <linearGradient id="fill" x2="0" y2="1">
    <stop stop-color="#238dff" stop-opacity=".65"/><stop offset="1" stop-color="#238dff" stop-opacity=".03"/>
  </linearGradient>
  <linearGradient id="line"><stop stop-color="#4896ff"/><stop offset=".64" stop-color="#60edff"/><stop offset="1" stop-color="#4b9fff"/></linearGradient>
</defs>
<rect width="1200" height="630" fill="url(#sky)"/>
<g font-family="Noto Sans CJK SC" fill="white">
  <path d="M76 78v13m13-32v32m13-44v44m13-24v24" fill="none" stroke="#59cbff" stroke-linecap="round" stroke-width="8"/>
  <text x="144" y="86" font-size="34" font-weight="700">Traffic Watch</text>
  <text x="1130" y="85" text-anchor="end" font-size="26" fill="#c7ddff">MIT  ·  OpenAPI  ·  MCP</text>
  <text x="65" y="204" font-size="86" font-weight="700" letter-spacing="2">流量观察</text>
  <text x="70" y="271" font-size="34" fill="#daedff">查网站流量，核对每个数字的来源</text>
  <text x="1130" y="185" font-size="26" text-anchor="end" fill="#daedff">中文维基百科 · 日浏览量</text>
  <text x="1130" y="262" font-size="62" font-weight="700" text-anchor="end">${total} <tspan font-size="32" fill="#7cdeff">PV</tspan></text>
  <path d="M70 360H1128M70 420H1128M70 480H1128M70 538H1128" fill="none" stroke="#abcaff" stroke-opacity=".2"/>
  <path d="${path} L1128 538H70Z" fill="url(#fill)"/>
  <path d="${path}" fill="none" stroke="url(#line)" stroke-linecap="round" stroke-linejoin="round" stroke-width="7"/>
  <circle cx="${peak[0]}" cy="${peak[1]}" r="21" fill="#5fe2ff" opacity=".26"/>
  <circle cx="${peak[0]}" cy="${peak[1]}" r="9" fill="white" stroke="#36d4fc" stroke-width="4"/>
  <g font-size="23" fill="#bbd2ef">
    <text x="70" y="585">Wikimedia Pageviews</text>
    <text x="1130" y="585" text-anchor="end">${date}  ·  UTC  ·  每小时浏览量</text>
  </g>
</g></svg>`);
