/* LexGuard AI 原型交互：hash 路由 + 轻量状态 + 纯前端 mock。 */
(() => {
  const DB = window.DB;
  const SCREENS = ["upload", "parse", "overview", "detail", "coverage", "party", "clean"];
  const state = {
    party: "seller",
    file: null,
    selectedRiskId: null,
    reviewing: false,
  };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const escapeHTML = (value) => String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

  let toastTimer = null;
  function toast(message) {
    const node = $("#toast");
    if (!node) return;
    node.textContent = message;
    node.classList.add("is-visible");
    window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => node.classList.remove("is-visible"), 2200);
  }

  function currentScreen() {
    const id = window.location.hash.replace("#", "");
    return SCREENS.includes(id) ? id : "upload";
  }

  function go(screen) {
    if (!SCREENS.includes(screen)) return;
    if (window.location.hash === `#${screen}`) {
      renderScreen();
      return;
    }
    window.location.hash = screen;
  }

  function setParty(party) {
    if (!DB.partyMeta[party]) return;
    state.party = party;
    $$("[data-party]").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.party === party);
    });
    $$("[data-party-label]").forEach((node) => {
      node.textContent = DB.partyMeta[party].label;
    });
    const hint = $("#party-hint");
    if (hint) hint.textContent = DB.partyMeta[party].hint;
    const focus = $("#party-focus-label");
    if (focus) focus.textContent = DB.partyMeta[party].label;
    syncCompareFocus();
    const screen = currentScreen();
    if (screen === "overview") renderOverview();
    if (screen === "detail") renderDetail();
    if (screen === "clean") renderClean();
  }

  function syncCompareFocus() {
    const grid = $(".compare-grid");
    if (!grid) return;
    grid.classList.add("has-focus");
    $$(".compare-card", grid).forEach((card) => {
      card.classList.toggle("is-focus", card.dataset.compare === state.party);
    });
  }

  function setFile(file) {
    state.file = file;
    const row = $("#file-row");
    const name = $("#file-name");
    const size = $("#file-size");
    const start = $("#start-review");
    if (!row || !name || !size || !start) return;
    name.textContent = file.name;
    size.textContent = `${file.size} · 本地解析，不上传文件`;
    row.classList.remove("is-hidden");
    start.disabled = false;
  }

  function clearFile() {
    state.file = null;
    $("#file-row")?.classList.add("is-hidden");
    $("#start-review")?.setAttribute("disabled", "disabled");
    const input = $("#file-input");
    if (input) input.value = "";
  }

  function formatSize(bytes) {
    if (!bytes) return "示例文件";
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  async function startReview() {
    if (state.reviewing) return;
    if (!state.file) {
      toast("先选择一份合同，再开始检查");
      return;
    }
    state.reviewing = true;
    const button = $("#start-review");
    const original = button.innerHTML;
    button.disabled = true;
    button.innerHTML = "正在解析条款…";
    try {
      await window.API.reviewContract({
        fileName: state.file.name,
        party: state.party,
      });
      state.selectedRiskId = null;
      toast("已生成演示审查结果");
      go("parse");
    } catch (error) {
      toast("演示数据加载失败，请重试");
    } finally {
      state.reviewing = false;
      button.disabled = false;
      button.innerHTML = original;
    }
  }

  function riskTag(level) {
    const map = { "高风险": "tag-high", "可谈点": "tag-mid", "无风险": "tag-neutral", "需人工确认": "tag-neutral" };
    return `<span class="tag ${map[level] || "tag-neutral"}">${escapeHTML(level)}</span>`;
  }

  function renderParse() {
    const name = $("#parse-file-name");
    if (name && state.file) name.textContent = state.file.name;
    $$("[data-party-label]").forEach((node) => {
      node.textContent = DB.partyMeta[state.party].label;
    });
  }

  function renderOverview() {
    const risks = DB.risks[state.party] || DB.risks.seller;
    const high = risks.filter((item) => item.risk_level === "高风险");
    const talk = risks.filter((item) => item.risk_level === "可谈点");
    const manual = risks.filter((item) => item.risk_level === "需人工确认");
    const visible = risks.filter((item) => item.risk_level !== "无风险");

    const highNode = $("#metric-high");
    const talkNode = $("#metric-talk");
    const manualNode = $("#metric-manual");
    const uncheckedNode = $("#metric-unchecked");
    if (highNode) highNode.textContent = high.length;
    if (talkNode) talkNode.textContent = talk.length;
    if (manualNode) manualNode.textContent = manual.length;
    if (uncheckedNode) uncheckedNode.textContent = DB.unchecked.length;

    const lead = $("#overview-lead");
    if (lead) lead.textContent = `当前按${DB.partyMeta[state.party].label}视角展示。`;
    const count = $("#risk-count-label");
    if (count) count.textContent = `共 ${visible.length} 条`;

    const list = $("#overview-risk-list");
    if (!list) return;
    if (!visible.length) {
      list.innerHTML = `<div class="empty-state">本轮未识别出高风险或可谈点，但仍需人工复核。</div>`;
      return;
    }
    list.innerHTML = visible.map((risk, index) => `
      <button class="risk-card" type="button" data-risk-id="${escapeHTML(risk.id)}">
        <span class="risk-rank">${String(index + 1).padStart(2, "0")}</span>
        <span class="risk-body">
          <span class="risk-title">${riskTag(risk.risk_level)}<strong>${escapeHTML(risk.risk_title)}</strong></span>
          <span class="risk-excerpt">${escapeHTML(risk.original_text)}</span>
          <span class="risk-location">${escapeHTML(risk.location)} · 原文位置由程序写入</span>
        </span>
        <svg class="icon"><use href="#i-chevron"></use></svg>
      </button>
    `).join("");
  }

  function renderDetail() {
    const risks = (DB.risks[state.party] || DB.risks.seller)
      .filter((item) => item.risk_level !== "无风险");
    if (!risks.length) {
      const rail = $("#detail-risk-list");
      if (rail) rail.innerHTML = `<div class="empty-state">当前立场下没有可展示的风险条目。</div>`;
      $("#detail-panel")?.classList.add("is-hidden");
      return;
    }
    $("#detail-panel")?.classList.remove("is-hidden");
    if (!risks.some((item) => item.id === state.selectedRiskId)) {
      state.selectedRiskId = risks[0].id;
    }
    const selected = risks.find((item) => item.id === state.selectedRiskId) || risks[0];

    const partyLabel = $("#detail-party-label");
    if (partyLabel) partyLabel.textContent = `${DB.partyMeta[state.party].short}视角`;

    const rail = $("#detail-risk-list");
    if (rail) {
      rail.innerHTML = risks.map((risk) => `
        <button class="rail-item ${risk.id === selected.id ? "is-active" : ""}" type="button" data-risk-id="${escapeHTML(risk.id)}">
          <span class="rail-tag ${risk.risk_level === "高风险" ? "ink-danger" : "ink-warning"}">${escapeHTML(risk.risk_level)}</span>
          <strong>${escapeHTML(risk.risk_title)}</strong>
        </button>
      `).join("");
    }

    const level = $("#detail-level");
    if (level) {
      level.textContent = selected.risk_level;
      const levelClass = selected.risk_level === "高风险" ? "tag-high" : selected.risk_level === "可谈点" ? "tag-mid" : "tag-neutral";
      level.className = `tag ${levelClass}`;
    }
    const clauseType = $("#detail-clause-type");
    if (clauseType) clauseType.textContent = selected.clause_type;
    const title = $("#detail-title");
    if (title) title.textContent = selected.risk_title;
    const location = $("#detail-location");
    if (location) location.textContent = selected.location;
    const excerpt = $("#detail-excerpt");
    if (excerpt) excerpt.textContent = selected.original_text;
    const reason = $("#detail-reason");
    if (reason) reason.textContent = selected.reason;
    const suggestion = $("#detail-suggestion");
    if (suggestion) suggestion.textContent = selected.suggestion;
    const replacement = $("#detail-replacement");
    if (replacement) replacement.textContent = selected.replacement_text || "该条信息不足，暂不提供替换文本。";
    const fallback = $("#detail-fallback");
    if (fallback) fallback.textContent = selected.fallback_plan || "暂无退让方案，需人工确认后补充。";

    const copy = $("#copy-replacement");
    if (copy) {
      copy.disabled = !selected.replacement_text;
      copy.onclick = () => copyText(selected.replacement_text);
    }
  }

  function renderPartyCompare() {
    const tagMap = {
      "高风险": ["tag-high", "高"],
      "可谈点": ["tag-mid", "谈"],
      "无风险": ["tag-neutral", "利"],
      "需人工确认": ["tag-neutral", "核"],
    };
    $$(".compare-card").forEach((card) => {
      const risks = DB.risks[card.dataset.compare] || [];
      const count = (level) => risks.filter((risk) => risk.risk_level === level).length;

      const metrics = $("[data-compare-metrics]", card);
      if (metrics) {
        metrics.innerHTML = `
          <div><strong class="ink-danger">${count("高风险")}</strong><span>高风险</span></div>
          <div><strong class="ink-warning">${count("可谈点")}</strong><span>可谈点</span></div>
          <div><strong>${count("需人工确认")}</strong><span>需人工确认</span></div>
          <div><strong>${count("无风险")}</strong><span>对我方有利</span></div>
        `;
      }

      const list = $("[data-compare-list]", card);
      if (list) {
        list.innerHTML = risks.map((risk) => {
          const [cls, label] = tagMap[risk.risk_level] || ["tag-neutral", "?"];
          return `<li><span class="tag ${cls}">${label}</span>${escapeHTML(risk.risk_title)}</li>`;
        }).join("");
      }
    });
  }

  function renderClean() {
    const clean = DB.clean;
    const name = $("#clean-file-name");
    if (name) name.textContent = clean.name;

    const meta = $("#clean-file-meta");
    if (meta) {
      const highText = clean.high ? `识别出 ${clean.high} 条高风险` : "本轮未识别出高风险";
      meta.textContent = `${clean.blocks} 个条款块 · ${DB.partyMeta[state.party].label} · ${highText}`;
    }

    const high = $("#clean-high");
    if (high) high.textContent = clean.high;
    const talk = $("#clean-talk");
    if (talk) talk.textContent = clean.talk;
    const mechanics = $("#clean-mechanics");
    if (mechanics) mechanics.textContent = `${clean.mechanicsPassed}/${clean.mechanicsTotal}`;
    const summary = $("#clean-summary");
    if (summary) summary.textContent = clean.summary;
  }

  async function copyText(text) {
    const value = String(text || "").trim();
    if (!value) {
      toast("该条没有可复制的替换文本");
      return;
    }
    try {
      await navigator.clipboard.writeText(value);
      toast("已复制替换文本");
    } catch (error) {
      const area = document.createElement("textarea");
      area.value = value;
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      try {
        document.execCommand("copy");
        toast("已复制替换文本");
      } catch (fallbackError) {
        toast("复制失败，请手动选择文本");
      }
      area.remove();
    }
  }

  function renderScreen() {
    const screen = currentScreen();
    document.body.dataset.screen = screen;
    $$(".screen").forEach((section) => {
      section.classList.toggle("is-active", section.dataset.screen === screen);
    });
    $$(".nav a").forEach((link) => {
      link.classList.toggle("active", link.dataset.nav === screen);
    });

    if (screen === "parse") renderParse();
    if (screen === "overview") renderOverview();
    if (screen === "detail") renderDetail();
    if (screen === "party") {
      renderPartyCompare();
      syncCompareFocus();
    }
    if (screen === "clean") renderClean();

    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function bindUpload() {
    const sample = $("#pick-sample");
    const pick = $("#pick-file");
    const input = $("#file-input");
    const clear = $("#clear-file");
    const start = $("#start-review");
    const zone = $("#dropzone");

    sample?.addEventListener("click", () => {
      setFile({
        name: "设备采购合同_示例.docx",
        size: "48 KB",
      });
      toast("已载入示例合同");
    });

    pick?.addEventListener("click", () => input?.click());
    input?.addEventListener("change", () => {
      const file = input.files?.[0];
      if (file) setFile({ name: file.name, size: formatSize(file.size) });
    });
    clear?.addEventListener("click", clearFile);
    start?.addEventListener("click", startReview);

    ["dragenter", "dragover"].forEach((eventName) => {
      zone?.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add("is-drag");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      zone?.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove("is-drag");
      });
    });
    zone?.addEventListener("drop", (event) => {
      const file = event.dataTransfer?.files?.[0];
      if (file) {
        setFile({ name: file.name, size: formatSize(file.size) });
        toast("已载入本地文件");
      }
    });
  }

  function bindGlobal() {
    document.addEventListener("click", (event) => {
      const goTarget = event.target.closest("[data-go]");
      if (goTarget) {
        go(goTarget.dataset.go);
        return;
      }

      const partyTarget = event.target.closest("[data-party]");
      if (partyTarget) {
        setParty(partyTarget.dataset.party);
        return;
      }

      const compareTarget = event.target.closest("[data-compare]");
      if (compareTarget) {
        setParty(compareTarget.dataset.compare);
        return;
      }

      const riskTarget = event.target.closest("[data-risk-id]");
      if (riskTarget) {
        state.selectedRiskId = riskTarget.dataset.riskId;
        go("detail");
      }
    });

    window.addEventListener("hashchange", renderScreen);
  }

  function init() {
    bindUpload();
    bindGlobal();
    setParty("seller");
    renderScreen();
    if (!window.location.hash) {
      window.history.replaceState(null, "", "#upload");
    }
  }

  init();
})();
