(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const str = (value, fallback = "Not recorded") => typeof value === "string" && value.trim() ? value : fallback;
  const arr = value => Array.isArray(value) ? value : [];
  const obj = value => value && typeof value === "object" && !Array.isArray(value) ? value : {};
  const statusNames = {
    pass: "Passed", warn: "Warning", fail: "Failed", untested: "Not tested", unavailable: "Unavailable",
    high: "High", critical: "Critical", medium: "Medium", low: "Low", info: "Info",
    completed: "Completed", success: "Successful", failed: "Failed", pending: "Pending", planned: "Planned",
    partial: "Partial", skipped: "Skipped", rolled_back: "Rolled back", verified: "Verified",
    applied: "Applied", blocked: "Blocked", not_attempted: "Not attempted"
  };
  const statusName = value => Object.hasOwn(statusNames, value) ? statusNames[value] : str(value, "Unknown");
  function element(name, value, cls) {
    const e = document.createElement(name);
    if (value !== undefined) e.textContent = value;
    if (cls) e.className = cls;
    return e;
  }
  function makeChip(status, value = statusName(status)) {
    const e = element("span", value, "chip");
    if (Object.hasOwn(statusNames,status)) e.classList.add(status);
    return e;
  }
  function empty(target, value) { target.append(element("p", value, "muted")); }
  function addField(dl, name, value) { dl.append(element("dt", name), element("dd", value)); }
  function describe(value) {
    if (typeof value === "string") return str(value);
    if (value === null || value === undefined) return "Not recorded";
    return JSON.stringify(value);
  }

  // Theme, print and downloads remain entirely local.
  const media = window.matchMedia("(prefers-color-scheme: dark)");
  function setTheme(dark) {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    $("theme").textContent = dark ? "Light mode" : "Dark mode";
    $("theme").setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
  }
  setTheme(media.matches);
  $("theme").addEventListener("click", () => setTheme(document.documentElement.dataset.theme !== "dark"));
  function download(contents, type, name) {
    const url = URL.createObjectURL(new Blob([contents], {type}));
    const a = element("a");
    a.href = url;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30_000);
  }
  let initiallyClosed = [];
  window.addEventListener("beforeprint", () => {
    initiallyClosed = Array.from(document.querySelectorAll("details:not([open])"));
    initiallyClosed.forEach(item => item.open = true);
  });
  window.addEventListener("afterprint", () => {
    initiallyClosed.forEach(item => item.open = false);
    initiallyClosed = [];
  });

  function healthView(report, checks) {
    const health = obj(report.health);
    const score = Number.isFinite(health.score) && health.score >= 0 && health.score <= 100 ? health.score : null;
    const assessed = Number.isInteger(health.assessed) && health.assessed >= 0 ? health.assessed : null;
    const total = Number.isInteger(health.total) && health.total >= 0 ? health.total : null;
    $("score").textContent = score === null ? "—" : String(score);
    $("score-unit").hidden = score === null;
    $("gauge").style.setProperty("--score", score === null ? "0%" : score + "%");
    $("coverage").textContent = assessed === null || total === null ? "Coverage unavailable" : assessed + " of " + total + " checks assessed";
    $("coverage").title = "The score reflects assessed checks only. It does not establish full connectivity or security.";
    const failed = checks.filter(c => c.status === "fail").length;
    const warned = checks.filter(c => c.status === "warn").length;
    const passed = checks.filter(c => c.status === "pass").length;
    const other = checks.length - failed - warned - passed;
    const mode = failed > 0 ? ["fail", "Issues detected"] : warned > 0 ? ["warn","Warnings found"] :
      passed > 0 ? ["pass", other ? "Assessed checks passed" : "All checks passed"] : ["untested","Not assessed"];
    const status = $("status");
    status.replaceWith(makeChip(...mode));
    document.querySelector(".hero-meta .chip").id = "status";
    for (const [label, count] of [["Passed", passed], ["Warnings", warned], ["Failed", failed], ["Not assessed", other]]) {
      const card = element("div", undefined, "metric");
      card.append(element("strong", String(count)), element("span", label));
      $("summary").append(card);
    }
  }

  // The path is a summary, not a discovered physical map.
  function topologyView(checks) {
    const definitions = [
      ["This device", /adapter|interface|wifi|wi-fi|ethernet|link/i],
      ["Gateway", /gateway|default.route/i],
      ["DNS", /dns|resolver/i],
      ["Internet", /internet|public.connectivity|external/i]
    ];
    const area = $("topology");
    const note = $("topology-note");
    for (const [name, matcher] of definitions) {
      const related = checks.filter(c => matcher.test(str(c.id, "") + " " + str(c.title, "")));
      const value = ["fail","warn","pass","unavailable","untested"].find(status => related.some(c => c.status === status)) || "untested";
      const node = element("button", undefined, "node");
      node.type = "button";
      node.setAttribute("aria-pressed", "false");
      node.append(element("span", name, "name"), makeChip(value));
      node.addEventListener("click", () => {
        for (const other of area.querySelectorAll("button")) other.setAttribute("aria-pressed", String(other === node));
        note.replaceChildren(element("strong", name + ": "));
        if (!related.length) note.append("No related check was recorded.");
        else {
          const list = element("ul");
          for (const check of related) list.append(element("li", str(check.title) + " • " + statusName(check.status) + ". " + str(check.summary)));
          note.append(list);
        }
      });
      area.append(node);
    }
    area.querySelector("button").click();
  }

  function diagnosticsView(checks) {
    const target = $("checks");
    if (!checks.length) empty(target, "No diagnostic checks were recorded.");
    for (const check of checks) {
      const item = element("details");
      const header = element("summary");
      const row = element("span", undefined, "row");
      row.append(element("span", str(check.title, str(check.id, "Diagnostic check"))), makeChip(check.status));
      header.append(row);
      const evidence = element("div", undefined, "evidence");
      evidence.append(element("p", str(check.summary, "No summary recorded.")));
      const observations = arr(check.evidence).filter(s => typeof s === "string");
      if (observations.length) {
        const list = element("ul");
        for (const s of observations) list.append(element("li", s));
        evidence.append(list);
      }
      if (check.command) evidence.append(element("p","Recorded command:"), element("code", describe(check.command)));
      item.append(header, evidence);
      target.append(item);
    }
  }
  function card(target, label, status) {
    const result = element("article", undefined, "card");
    const header = element("div", undefined, "card-head");
    header.append(element("h3", label));
    if (status) header.append(makeChip(status));
    result.append(header);
    target.append(result);
    return result;
  }
  function findingsView(findings) {
    const target = $("findings");
    if (!findings.length) empty(target, "No findings were recorded. This is not a guarantee that the network has no problems.");
    for (const entry of findings) {
      const result = card(target, str(entry.title, "Finding"), entry.severity);
      result.append(element("p", str(entry.explanation, "No explanation recorded.")));
      const recommendation = element("p");
      recommendation.append(element("strong", "Next step: "), str(entry.recommendation, "No recommendation recorded."));
      result.append(recommendation);
      const ids = arr(entry.check_ids).filter(s => typeof s === "string");
      if (ids.length) result.append(element("p", "Evidence: " + ids.join(", "), "muted"));
    }
  }
  function repairsView(repairs) {
    const target = $("repairs");
    if (!repairs.length) empty(target, "No repairs were recorded. This report does not apply changes.");
    for (const repair of repairs) {
      const result = card(target, str(repair.title, "Repair"), repair.status);
      const record = element("dl", undefined, "record-list");
      for (const [title, value] of [["Verification",repair.verification],["Rollback",repair.rollback],["Before",repair.before],["After",repair.after]]) {
        addField(record, title, describe(value));
      }
      result.append(record);
    }
  }

  // Graph only measured entries. Invalid entries break the plotted line.
  function chartsView(checks) {
    const target = $("charts");
    const namespace = "http://www.w3.org/2000/svg";
    function svg(name, attributes) {
      const node = document.createElementNS(namespace, name);
      for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, String(value));
      return node;
    }
    for (const check of checks) {
      const samples = arr(check.samples);
      const valid = samples.filter(Number.isFinite);
      if (!valid.length) continue;
      const min = valid.reduce((a,b) => Math.min(a,b));
      const max = valid.reduce((a,b) => Math.max(a,b));
      const unit = str(check.unit, "");
      const result = card(target, str(check.title, "Measured samples"), check.status);
      const chart = svg("svg", {viewBox:"0 0 320 100", class:"chart", role:"img", "aria-label": valid.length + " measured samples" + (unit ? " in " + unit : "")});
      for (const y of [12,43,74]) chart.append(svg("line",{x1:22,x2:308,y1:y,y2:y,class:"gridline"}));
      let previous = null;
      samples.forEach((sample,index) => {
        if (!Number.isFinite(sample)) { previous = null; return; }
        const x = samples.length === 1 ? 165 : 22 + 286 * index / (samples.length - 1);
        const y = max === min ? 43 : 74 - 62 * ((sample / 2 - min / 2) / (max / 2 - min / 2));
        if (previous && Number.isFinite(y)) chart.append(svg("line",{x1:previous.x,y1:previous.y,x2:x,y2:y,class:"series"}));
        if (!Number.isFinite(y)) { previous = null; return; }
        const dot = svg("circle",{cx:x,cy:y,r:3,class:"dot"});
        const tooltip = svg("title",{});
        tooltip.textContent = "Sample " + (index + 1) + ": " + sample + (unit ? " " + unit : "");
        dot.append(tooltip);
        chart.append(dot);
        previous = {x,y};
      });
      const label = svg("text",{x:22,y:94});
      label.textContent = "Sample order →";
      chart.append(label);
      result.append(chart, element("p", valid.length + " recorded · min " + min + " · max " + max + (unit ? " " + unit : ""), "muted"));
      const details = element("details");
      const list = element("ol",undefined,"evidence");
      for (const sample of samples) list.append(element("li",Number.isFinite(sample) ? String(sample) + (unit ? " " + unit : "") : "Not available"));
      details.append(element("summary","View values"),list);
      result.append(details);
    }
    if (!target.childElementCount) empty(target, "No numeric series was recorded. Missing measurements are not plotted as zero.");
  }

  // The generator embeds an escaped JSON document. All report text is added as text nodes.
  try {
    const dataNode = $("report-data");
    const report = obj(JSON.parse(dataNode.textContent));
    if (report.schema_version !== "1.0") throw new Error("Unsupported report schema");
    const checks = arr(report.checks).map(obj);
    const device = obj(report.device);
    const scope = obj(report.scope);
    $("demo-banner").hidden = report.mode !== "demo";
    const time = str(report.generated_at, "");
    $("timestamp").textContent = time ? "Generated " + time : "Time not recorded";
    for (const [key, value] of [
      ["Operating system",str(device.platform)],
      ["OS release",str(device.release)],
      ["Distribution",str(device.distribution)],
      ["Privilege",describe(device.privilege)],
      ["Remote session",device.remote_session === true ? "Detected" : device.remote_session === false ? "Not detected" : describe(device.remote_session)],
      ["Explicit target",scope.target_provided === true ? "Provided" : scope.target_provided === false ? "Not provided" : "Not recorded"],
      ["Internet checks",scope.online === true ? "Opted in" : scope.online === false ? "Not requested" : "Not recorded"]
    ]) addField($("device"),key,value);
    healthView(report,checks);
    topologyView(checks);
    findingsView(arr(report.findings).map(obj));
    chartsView(checks);
    diagnosticsView(checks);
    repairsView(arr(report.repairs).map(obj));
    $("json-export").addEventListener("click", () => download(JSON.stringify(report,null,2) + "\n", "application/json", "network-report.json"));
    $("html-export").addEventListener("click", () => {
      const root = document.documentElement.cloneNode(true);
      for (const id of ["summary","device","topology","topology-note","findings","charts","checks","repairs"]) {
        root.querySelector("#" + id).replaceChildren();
      }
      download("<!doctype html>\n" + root.outerHTML, "text/html", "report.html");
    });
    $("print").addEventListener("click", () => window.print());
    for (const id of ["json-export","html-export","print"]) $(id).disabled = false;
  } catch {
    $("notice").hidden = false;
    $("notice").textContent = "This report has missing or unreadable data. Regenerate it with the offline FixMyNetwork exporter.";
  }
})();

