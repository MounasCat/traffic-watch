// Embed the same routing logic and disclosure rules as the Worker. No live providers.
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";
import { packIndex } from "./pack-index.mjs";

const output = process.argv[2];
if (!output) throw new Error("Supply an HTML destination");
const result = await build({
  entryPoints: [
    fileURLToPath(new URL("../src/domestic-offline.js", import.meta.url)),
  ],
  bundle: true,
  plugins: [packIndex()],
  write: false,
  target: "es2022",
  minify: true,
  charset: "utf8",
});
const code = result.outputFiles[0].text.replaceAll(/<\/script/gi, "<\\/script");
const css = await Promise.all(
  [
    "signal-report.css",
    "domestic.css",
    "precision.css",
    "horizons.css",
    "reach.css",
    "showcase/feedback.css",
  ].map((name) => readFile(new URL("../src/" + name, import.meta.url), "utf8")),
);
const html = `<!doctype html>
<html lang="zh-CN">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>流量观察 · 浏览量估算与验证</title>
<style>
${css.join("\n")}
:root{--reveal:cubic-bezier(.16,1,.3,1)}
[hidden]{display:none!important}
main{max-width:1060px}
header{padding:18px 0}
header span{font-size:.93rem} #stamp{display:inline;overflow-wrap:anywhere}
header nav{margin-top:10px;gap:0 1.25rem;flex-wrap:wrap}header nav a{text-decoration:none;font-size:.92rem;line-height:44px;white-space:nowrap}header h1{font-size:clamp(2rem,4.4vw,3.1rem)}
section{margin-bottom:20px;gap:12px}
form{display:flex;gap:10px}
input,button{font:inherit;min-height:46px;color:var(--ink);border-radius:14px;border:1px solid var(--border);padding:.5rem .9rem;background:var(--subtle)}
input{min-width:0;flex:1;font-size:16px}
button{cursor:pointer;transition:transform .3s var(--reveal)}
button:active{transform:scale(.97)}
form button{background:#0071e3;color:white;border:none;padding-inline:1.5rem}
nav{display:flex;flex-wrap:wrap;gap:0 1.1rem}
nav button,#disclosure button{background:transparent;border:0;color:var(--accent);font-size:.92rem;padding:0;min-height:44px}
#disclosure button{display:block;text-align:left}
#result {border-top:1px solid var(--border);padding-top:16px;min-width:0}
#domain{overflow-wrap:anywhere;letter-spacing:-.02em;font-size:clamp(20px,3vw,25px)}
#disclosure{font-size:.94rem;color:var(--muted)}
#disclosure strong{display:block;color:var(--ink);font-size:clamp(26px,4vw,40px);letter-spacing:-.03em;line-height:1.45}
#domestic-estimate:not([hidden]){margin-bottom:0}
#industry{margin-block:5px 14px}
footer{line-height:1.7}
@media (max-width:460px){nav{column-gap:.9rem; flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}nav button{flex:none}form button{padding-inline:1rem}header p{font-size:.94rem}}
@media (prefers-reduced-motion:reduce){button:active{transform:none}}
</style>
<main>
<header>
<span>流量观察　/　离线快照　<span id="stamp"></span></span>
<h1>浏览量估算与验证</h1>
<p>输入网址核对流量与来源，比较相似站点，或用日数据预测接下来 1 天、7 天和 30 天的浏览量。查询和试算均在本机完成。</p>
<nav aria-label="页内导航"><a href="#evidence-library">网站披露</a><a href="#depth-study">访客换算</a><a href="#transfer-study">同城校准</a><a href="#cn-months-study">全站月报</a><a href="#cn-sites-study">国内回测</a><a href="#reach-study">网址估算</a><a href="#recovery-study">缺失数据</a><a href="#horizon-study">多周期预测</a><a href="#precision-study">对比算法</a><a href="#pr-calculator" id="try-next">次日预测</a><a href="#domestic-study">年报验证</a></nav>
</header>
<section aria-label="查询网站">
<form id="lookup" autocomplete="off">
<input id="site" aria-label="网站域名或网址" inputmode="url" list="match" spellcheck="false" required placeholder="输入域名或网址">
<datalist id="match"></datalist>
<button type="submit">查询</button>
</form>
<nav aria-label="示例网站">
<button data-host="blog.diqigan.cn">小站试算</button>
<button data-host="hoa.moe">哈深课程共享站</button>
<button data-host="pengs.top">Peng 的博客</button>
<button data-host="m18.com">麦考林</button>
<button data-host="www.suzhou.gov.cn">苏州市政府</button>
<button data-host="zsb.jmu.edu.cn">集大招生办</button>
<button data-host="autohome.com.cn">汽车之家</button>
<button data-host="www.suda.edu.cn">苏州大学</button>
<button data-host="zh.wikipedia.org">中文维基</button>
<button data-host="xxgk.fudan.edu.cn">复旦信息公开网</button>
<button data-host="36kr.com">36 氪</button>
<button data-host="forum.cocos.org">Cocos 社区</button>
<button data-host="meta.appinn.net">小众软件论坛</button>
<button data-host="xxgk.usst.edu.cn">上海理工信息公开网</button>
<button data-host="v2ex.com">V2EX</button>
<button data-host="www.ahjzu.edu.cn">安徽建筑大学</button>
<button data-host="www.ahqy.gov.cn">青阳县政府</button>
<button data-host="www.seu.edu.cn">东南大学</button>
<button data-host="lemonde.fr">法国世界报</button>
<button data-host="wuhan.gov.cn">武汉市政府</button>
<button data-host="qiaojia.gov.cn">巧家县政府</button>
<button data-host="jingjiang.gov.cn">靖江市政府</button>
<button data-host="www.jd.com">京东</button>
<button data-host="gddongyuan.gov.cn">东源县政府</button>
<button data-host="racingsportscars.com">捷克计数器</button>
</nav>
<p id="error" role="alert" hidden>请输入有效域名或公开 HTTP 网址。</p>
<div id="result" aria-live="polite" hidden>
<h2 id="domain"></h2>
<div id="industry" hidden></div>
<div id="disclosure"></div>
<details id="hz-report" hidden><summary>多周期浏览量预测</summary><div></div></details>
<aside id="domestic-estimate" hidden></aside>
<aside id="site-evidence" hidden></aside>
<aside id="cn-site-check" aria-label="本站历史回测" hidden></aside>
<aside id="reach" hidden></aside>
</div>
</section>
<section id="evidence-library"></section>
<section id="depth-study"></section>
<section id="transfer-study"></section>
<section id="cn-months-study"></section>
<section id="cn-sites-study" aria-label="国内网站回测"></section>
<section id="reach-study" aria-label="网址估算回测"></section>
<section id="recovery-study" aria-label="缺失信号评测"></section>
<section id="horizon-study" aria-label="多周期浏览量预测"></section>
<section id="precision-study" aria-label="对比算法与预测"></section>
<section id="domestic-study" aria-label="国内政务网站估算评测"></section>
<footer>年报只说明相应网站的全年数据。高校、媒体和电商不沿用政务模型。目录分类来自站长之家，可能随时间变化。链接排名来自 Common Crawl 的 2025 年秋季主机图。模型只作回顾性研究，不能据此推断今日或近 30 天访问量。</footer>
</main>
<script>${code}</script>
</html>`;
await writeFile(output, html);
