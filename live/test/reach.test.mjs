import assert from "node:assert/strict";
import test from "node:test";
import { parseHTML } from "linkedom";
import study from "./fixtures/reach-results.json" with { type: "json" };
import months from "./fixtures/market.json" with { type: "json" };
import regional from "./fixtures/regional.json" with { type: "json" };
import dap from "./fixtures/dap-calibration.json" with { type: "json" };
import { domainReach } from "../src/reach.js";
import { setupReach, showReach } from "../src/reach-view.js";
import { campusReport, campuses } from "../src/campus.js";
import { selectReports } from "../src/report-order.js";

const query = (h) => domainReach(new URL("https://" + h));
test("CV+ and reference names reproduce Python with regional inputs and global fallback", () => {
  for (const [h, checks] of Object.entries(regional)) {
    const items = query(h).scenarios;
    for (const [key, expected] of Object.entries(checks)) {
      const updated = key === "fr" && months[h]?.updated;
      const legacy = !updated && !expected.near && study.checks[h]?.[key]?.near;
      const { values, peers, near } = updated
        ? { ...months[h], near: true }
        : legacy
          ? study.checks[h][key]
          : expected;
      const row = items?.find((s) => s.key === key);
      assert.equal(!!row, near);
      if (row && key === "fr")
        assert.equal(Boolean(row.monthly), Boolean(updated));
      if (!near) continue;
      assert.equal(row.original, Boolean(legacy));
      const [point, lo, hi] = key === "us" && !legacy ? dap[h] : values;
      assert.equal(row.wide, Math.ceil(hi) > 100 * Math.floor(lo));
      assert.deepEqual(
        [row.estimate, row.low, row.high],
        [
          key === "regional" ? undefined : Math.round(point),
          Math.floor(lo),
          Math.ceil(hi),
        ],
      );
      assert.deepEqual(
        row.peers.map((p) => p.name),
        peers,
      );
    }
  }
});
test("domain summaries keep missing months distinct from zero and reject page paths", () => {
  const item = query("www.suda.edu.cn");
  assert.deepEqual(item.weights, [0, 0, 1, 1, 0, 0]);
  assert.equal(item.tier, null);
  assert.equal(item.university.position, 47);
  assert.equal(item.scenarios, undefined);
  for (const input of [
    "www.suda.edu.cn/path",
    "other.suda.edu.cn",
    "suda.edu.cn.invalid",
    "suda.edu.cn?tab=x",
    "suda.edu.cn:444",
    "user@suda.edu.cn",
  ])
    assert.equal(query(input), null);
  assert.ok(query("www.edu.cn"));
  assert.equal(query("lemonde.fr").scenarios, undefined);
  assert.equal(query("www.nasa.gov").scenarios, undefined);
});
test("report changes do not expose wide point values or override disclosed statistics", () => {
  const { document } = parseHTML('<aside id="reach"></aside>');
  const panel = document.getElementById("reach");
  const reach = query("36kr.com");
  assert.equal(
    selectReports({ reach }, [{ source: "test", metric: "rank" }]).reach,
    reach,
  );
  showReach(document, reach, false);
  assert.match(panel.textContent, /2,184,848 PV/);
  assert.match(panel.textContent, /区间过宽/);
  assert.match(panel.textContent, /强制评分时，106\/181/);
  assert.match(panel.textContent, /另测 18 站中仅 1 站达标/);
  const us = reach.scenarios.find((r) => r.key === "us");
  assert.ok(us.wide);
  assert.ok(!panel.textContent.includes(us.estimate.toLocaleString("zh-CN")));
  showReach(document, reach, true);
  assert.equal(panel.querySelectorAll(".reach-case").length, 0);
  showReach(document, null, false);
  assert.equal(panel.textContent, "");
  assert.equal(panel.hidden, true);
});
test("combined click counts and partial section counts never become school-wide PV", () => {
  assert.equal(campusReport(new URL("https://www.ncut.edu.cn/")), null);
  assert.equal(
    campuses.filter((r) => r.joint && r.host === "www.ncut.edu.cn").length,
    2,
  );
  const report = campusReport(new URL("https://xxgk.gzucm.edu.cn/"));
  assert.match(report.facts[1].value, /仅学校基本信息栏目/);
  assert.match(report.disclosures[1].period, /缺 2022/);
});

test("regional-only estimates keep bounds and campus origin scope separate", () => {
  const { document } = parseHTML('<aside id="reach"></aside>');
  const panel = document.querySelector("#reach");
  const onlySubdomains = query("shufe.edu.cn");
  assert.ok(onlySubdomains.tier && onlySubdomains.regional.cnOrigins);
  assert.equal(onlySubdomains.regional.cnHomeTier, 0);
  assert.equal(onlySubdomains.scenarios, undefined);
  const school = query("suda.edu.cn");
  assert.deepEqual(school.university.homeTiers, Array(6).fill(50000));
  assert.equal(school.regional.cnOrigins, 26);
  showReach(document, school, false);
  assert.match(panel.textContent, /主站进入前 50,000 档/);
  assert.match(panel.textContent, /暂不试算/);
  const item = query("ahjzu.edu.cn");
  assert.equal(item.scenarios[0].estimate, undefined);
  showReach(document, item, false);
  assert.match(panel.textContent, /仅提供区间/);
  assert.match(panel.textContent, /150,670 – 787,237 PV/);
  assert.doesNotMatch(panel.textContent, /美国联邦|undefined|NaN/);
  showReach(document, item, true);
  assert.doesNotMatch(panel.textContent, /仅提供区间/);
  showReach(document, query("v2ex.com"), false);
  assert.match(panel.textContent, /29,205,639 PV/);
  assert.doesNotMatch(panel.textContent, /中国区主站排名档位/);
});

test("compact predictions, peer selection and unusual combinations agree with Python", () => {
  const { document } = parseHTML('<aside id="reach"></aside>');
  for (const [host, expected] of Object.entries(months)) {
    if (!expected.updated) continue;
    const item = query(host);
    const row = item.scenarios.find((s) => s.key === "fr");
    assert.equal(row.monthly, true);
    const [p, low, high] = expected.values;
    assert.deepEqual(
      [row.estimate, row.low, row.high],
      [Math.round(p), Math.floor(low), Math.ceil(high)],
    );
    assert.deepEqual(
      row.peers.map((p) => p.name),
      expected.peers,
    );
    assert.equal(row.atypical, expected.atypical);
    showReach(document, item, false);
    const text = document.getElementById("reach").textContent;
    assert.equal(text.includes("信号组合在参考组中较少见"), expected.atypical);
    assert.match(text, /142\/161/);
  }
  showReach(document, query("www.irubik.cn"), false);
  assert.match(
    document.getElementById("reach").textContent,
    /62 个内容页.*1,079 PV.*1,081 PV/,
  );
});

test("the page separates coverage, forced estimates and fixed-snapshot month checks", () => {
  const { document, window } = parseHTML(
    '<section id="reach-study"></section>',
  );
  setupReach(document);
  const root = document.getElementById("reach-study");
  const select = document.getElementById("reach-group");
  const vendor = document.getElementById("reach-vendor");
  assert.match(root.textContent, /142 \/ 161/);
  const table = root.querySelectorAll("#reach-cost tbody tr");
  assert.equal(table.length, 4);
  assert.match(table[2].textContent, /68 站.*144\.8.*1\.298 倍/);
  assert.match(root.textContent, /10 站因相似样本不足/);
  assert.match(vendor.textContent, /15 站.*本项目 13 个，Semrush 推算 8 个/);
  for (const [key, expected] of [
    ["lean_all", /150 \/ 171/],
    ["lean_oct", /29 \/ 38/],
    ["lean_pro", /12 \/ 14/],
    ["lean_transfer", /90 \/ 181/],
    ["month", /144 \/ 171/],
    ["us", /106 \/ 181/],
    ["transfer_fr", /124 \/ 171/],
  ]) {
    select.querySelector('option[value="' + key + '"]').selected = true;
    select.dispatchEvent(new window.Event("change"));
    assert.match(root.textContent, expected);
    assert.doesNotMatch(root.textContent, /undefined|NaN/);
    assert.equal(vendor.hidden, key !== "lean_all");
    if (key === "us") {
      assert.match(root.textContent, /174 站区间、0 站单点/);
      assert.match(root.textContent, /320 降到 181/);
      assert.match(root.textContent, /平均 P90 从 8\.853 倍变为 9\.105 倍/);
      assert.match(root.textContent, /区间仅覆盖 9 站/);
    }
    if (key === "lean_all")
      assert.match(
        vendor.textContent,
        /18 站.*本项目 15 个，Semrush 推算 8 个/,
      );
    if (key === "lean_oct")
      assert.doesNotMatch(
        document.getElementById("reach-context").textContent,
        /按域名五折/,
      );
  }
});
