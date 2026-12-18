/* Student Handbook Search: front end. No framework, no build step. */
(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const API = (window.SHS_API_BASE || "") + "/api";
  const RECENT_KEY = "shs-recent";

  const state = {
    mode: "answer",        // "answer" | "search"
    handbook: "",          // slug or ""
    handbooks: [],
    last: null,            // last ask result
    cameFromAnswer: false,
  };

  // ------------------------------------------------------------------ utils

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const markSnippet = (s) => esc(s).replace(/\[\[/g, "<mark>").replace(/\]\]/g, "</mark>");
  const paragraphs = (text) =>
    String(text).split(/\n\s*\n/).map((p) => p.replace(/\s+/g, " ").trim()).filter(Boolean);
  const icon = (name) => ({
    check: '<svg viewBox="0 0 24 24"><path d="M20 6 9 17l-5-5"/></svg>',
    alert: '<svg viewBox="0 0 24 24"><path d="M12 9v4m0 4h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>',
    help: '<svg viewBox="0 0 24 24"><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3m.1 4h.01M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20Z"/></svg>',
    copy: '<svg viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
    up: '<svg viewBox="0 0 24 24"><path d="M7 10v12M15 5.9 14 10h5.8a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 18.4 22H7V10l4-8a3.1 3.1 0 0 1 4 3.9Z"/></svg>',
    down: '<svg viewBox="0 0 24 24"><path d="M17 14V2M9 18.1 10 14H4.2a2 2 0 0 1-2-2.3l1.4-8A2 2 0 0 1 5.6 2H17v12l-4 8a3.1 3.1 0 0 1-4-3.9Z"/></svg>',
    link: '<svg viewBox="0 0 24 24"><path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/></svg>',
  }[name]);

  async function api(path, opts = {}) {
    const res = await fetch(API + path, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch (_) { /* ignore */ }
      throw new Error(typeof detail === "string" ? detail : "Request failed");
    }
    return res.json();
  }

  let toastTimer;
  function toast(msg) {
    const t = $("#toast");
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => (t.hidden = true), 2600);
  }

  const handbookTitle = (slug) => state.handbooks.find((h) => h.slug === slug)?.title || slug;

  // ------------------------------------------------------------------ recent questions

  const getRecent = () => { try { return JSON.parse(localStorage.getItem(RECENT_KEY)) || []; } catch (_) { return []; } };
  function pushRecent(q) {
    const list = [q, ...getRecent().filter((x) => x.toLowerCase() !== q.toLowerCase())].slice(0, 6);
    localStorage.setItem(RECENT_KEY, JSON.stringify(list));
    renderRecent();
  }
  function renderRecent() {
    const list = getRecent();
    $("#recent-col").hidden = list.length === 0;
    $("#recent").innerHTML = list.map((q) => `<li><button type="button" data-ask="${esc(q)}">${esc(q)}</button></li>`).join("");
  }

  // ------------------------------------------------------------------ routing

  function navigate(url, { replace = false } = {}) {
    if (replace) history.replaceState({}, "", url);
    else history.pushState({}, "", url);
    route();
  }

  function setActiveNav(path) {
    $$(".topnav a").forEach((a) => {
      const href = a.getAttribute("href");
      const on = href === "/" ? path === "/" : path.startsWith(href);
      a.toggleAttribute("aria-current", on);
      if (on) a.setAttribute("aria-current", "page");
    });
  }

  function showView(id) {
    $$(".view").forEach((v) => (v.hidden = v.id !== id));
  }

  function route() {
    const { pathname, search, hash } = location;
    setActiveNav(pathname);
    closeDrawer();
    if (pathname.startsWith("/read/")) {
      showView("view-read");
      openReader(decodeURIComponent(pathname.slice(6)), hash.slice(1));
      return;
    }
    if (pathname.startsWith("/handbooks")) {
      showView("view-handbooks");
      document.title = "Handbooks · Student Handbook Search";
      renderHandbookList();
      return;
    }
    showView("view-ask");
    const params = new URLSearchParams(search);
    const q = params.get("q") || "";
    state.handbook = params.get("hb") || "";
    state.mode = params.get("mode") === "search" ? "search" : "answer";
    syncControls();
    $("#q").value = q;
    if (q) run(q);
    else resetHome();
  }

  function resetHome() {
    document.title = "Student Handbook Search";
    $("#view-ask").classList.remove("compact");
    $("#starter").hidden = false;
    $("#results").innerHTML = "";
  }

  function urlFor(q) {
    const p = new URLSearchParams();
    if (q) p.set("q", q);
    if (state.handbook) p.set("hb", state.handbook);
    if (state.mode === "search") p.set("mode", "search");
    const s = p.toString();
    return "/" + (s ? "?" + s : "");
  }

  // ------------------------------------------------------------------ controls

  function syncControls() {
    $$(".segmented button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.mode === state.mode)));
    $$("#handbook-filter .chip").forEach((c) => c.setAttribute("aria-checked", String(c.dataset.hb === state.handbook)));
    $("#ask-btn .btn-label").textContent = state.mode === "search" ? "Search" : "Ask";
    $("#q").placeholder = state.mode === "search" ? "Search all sections, e.g. re-sit" : "e.g. How do I appeal a grade?";
  }

  function renderFilter() {
    const chips = [{ slug: "", title: "All handbooks" }, ...state.handbooks];
    $("#handbook-filter").innerHTML = chips
      .map((h) => `<button type="button" class="chip" role="radio" data-hb="${esc(h.slug)}" aria-checked="false">${esc(shortTitle(h.title))}</button>`)
      .join("");
    syncControls();
  }
  const shortTitle = (t) => t.replace(/\s*(Handbook|Guide)$/i, "");

  // ------------------------------------------------------------------ ask / search

  let inflight = 0;
  async function run(q) {
    const ticket = ++inflight;
    $("#view-ask").classList.add("compact");
    $("#starter").hidden = true;
    window.scrollTo({ top: 0 });
    const results = $("#results");
    results.setAttribute("aria-busy", "true");
    $("#ask-btn").classList.add("loading");
    document.title = `${q} · Student Handbook Search`;

    try {
      if (state.mode === "search") {
        results.innerHTML = skeleton(false);
        const qs = new URLSearchParams({ q, limit: "12" });
        if (state.handbook) qs.set("handbook", state.handbook);
        const r = await api("/search?" + qs);
        if (ticket !== inflight) return;
        renderSearch(r);
      } else {
        results.innerHTML = skeleton(true);
        const stepTimer = animateSteps();
        const r = await api("/ask", { method: "POST", body: JSON.stringify({ question: q, handbook: state.handbook || null }) });
        clearInterval(stepTimer);
        if (ticket !== inflight) return;
        state.last = r;
        pushRecent(q);
        if (r.status === "answered") renderAnswer(r);
        else if (r.status === "clarify") renderClarify(r);
        else renderDeclined(r);
      }
    } catch (err) {
      if (ticket !== inflight) return;
      results.innerHTML = `<div class="notice warn"><span class="badge warn">${icon("alert")} Something went wrong</span>
        <h3>The search service didn’t respond.</h3><p>${esc(err.message)}</p>
        <div class="next-steps"><button class="btn-ghost" type="button" data-retry>Try again</button></div></div>`;
    } finally {
      if (ticket === inflight) {
        results.setAttribute("aria-busy", "false");
        $("#ask-btn").classList.remove("loading");
      }
    }
  }

  function skeleton(withSteps) {
    const steps = withSteps
      ? `<div class="thinking" aria-hidden="true"><span class="step on">Searching handbooks</span>·<span class="step">Checking evidence</span>·<span class="step">Drafting</span>·<span class="step">Verifying citations</span></div>`
      : "";
    return `${steps}<div class="result-grid"><div class="card skeleton"><div class="sk h22"></div><div class="sk"></div><div class="sk w80"></div><div class="sk w60"></div></div>
      <div class="card skeleton"><div class="sk w40"></div><div class="sk"></div><div class="sk w80"></div></div></div>`;
  }

  function animateSteps() {
    let i = 0;
    return setInterval(() => {
      const steps = $$(".thinking .step");
      if (!steps.length) return;
      i = Math.min(i + 1, steps.length - 1);
      steps.forEach((s, j) => s.classList.toggle("on", j === i));
    }, 450);
  }

  function evidenceMeter(ev) {
    if (!ev) return "";
    const pct = Math.round((ev.coverage || 0) * 100);
    const title = ev.missing?.length ? `Not found: ${ev.missing.join(", ")}` : "Every key term in your question appears in the sources";
    return `<span class="evidence" title="${esc(title)}">Evidence <span class="meter"><span style="width:${pct}%"></span></span> ${pct}%</span>`;
  }

  function modeNote(mode) {
    if (mode === "llm") return "Drafted by Claude from the sources, then checked sentence by sentence";
    if (mode === "extractive-fallback") return "The language model was unavailable, so these are quoted handbook sentences";
    return "Quoted directly from the handbook";
  }

  function sourceCard(c, { numbered = true } = {}) {
    return `<button type="button" class="source" data-source="${c.id}" ${numbered ? `data-n="${c.n}"` : ""}>
      ${numbered ? `<span class="cite n" aria-hidden="true">${c.n}</span>` : ""}
      <p class="doc">${esc(c.doc_title)}</p>
      <p class="heading">${esc(c.label)}</p>
      <p class="snippet">${c.snippet ? markSnippet(c.snippet) : esc(c.text.slice(0, 220))}</p>
      <p class="open">Read passage →</p>
    </button>`;
  }

  function renderAnswer(r) {
    const n = r.citations.length;
    const sentences = r.sentences
      .map((s, i) => {
        const cites = s.citations.map((c) => `<a class="cite" href="#source-${c}" data-n="${c}" aria-label="Source ${c}">${c}</a>`).join("");
        return `<span class="sent" data-sent="${i}" data-cites="${s.citations.join(",")}">${esc(s.text)}</span>${cites} `;
      })
      .join("");
    const dropped = r.dropped?.length
      ? `<details class="dropped"><summary>${r.dropped.length} drafted sentence${r.dropped.length > 1 ? "s" : ""} removed because ${r.dropped.length > 1 ? "they" : "it"} couldn’t be matched to a source</summary>
         <ul>${r.dropped.map((d) => `<li>“${esc(d.text)}” <span class="muted">(${esc(d.why)})</span></li>`).join("")}</ul></details>`
      : "";
    const scope = r.handbook ? ` · in ${esc(shortTitle(handbookTitle(r.handbook)))}` : "";

    $("#results").innerHTML = `
      <div class="result-grid">
        <article class="card answer-card" aria-labelledby="answer-q">
          <h2 class="question" id="answer-q">${esc(r.question)}</h2>
          <div class="status-row">
            <span class="badge ok">${icon("check")} Answered from ${n} source${n > 1 ? "s" : ""}</span>
            ${evidenceMeter(r.evidence)}
            <span>${r.latency_ms} ms${scope}</span>
          </div>
          <p class="answer-text">${sentences}</p>
          ${dropped}
          <div class="answer-foot">
            <span class="note">${esc(modeNote(r.mode))}</span>
            <div class="actions">
              <button type="button" class="btn-ghost" data-copy>${icon("copy")} Copy</button>
              <button type="button" class="btn-ghost" data-feedback="1" aria-pressed="false" aria-label="Helpful">${icon("up")}</button>
              <button type="button" class="btn-ghost" data-feedback="0" aria-pressed="false" aria-label="Not helpful">${icon("down")}</button>
            </div>
          </div>
        </article>
        <aside class="sources" aria-label="Sources">
          <div class="sources-head"><h2 class="eyebrow">Sources</h2></div>
          ${r.citations.map((c) => `<div id="source-${c.n}">${sourceCard(c)}</div>`).join("")}
          ${r.related?.length ? `<h2 class="eyebrow related-title">Also relevant</h2>${r.related.map((p) => sourceCard(p, { numbered: false })).join("")}` : ""}
        </aside>
      </div>`;
  }

  function renderDeclined(r) {
    const reason = r.reason || {};
    const missing = r.evidence?.missing?.length
      ? `<div class="missing" aria-label="Terms not found">${r.evidence.missing.map((t) => `<span>${esc(t)}</span>`).join("")}</div>`
      : "";
    const titles = {
      no_match: "The handbooks don’t cover this.",
      not_covered: "I can’t find this in the handbooks.",
      model_insufficient: "The handbooks don’t say enough to answer this.",
      unverified: "I couldn’t back up an answer with a source.",
      empty: "What would you like to know?",
      too_long: "That question is a bit long.",
      refused: "I can’t help with that question.",
    };
    const related = r.related?.length
      ? `<h2 class="eyebrow related-title">Closest sections, in case they help</h2>
         <div class="search-list" style="margin:0">${r.related.map((p) => sourceCard(p, { numbered: false })).join("")}</div>`
      : "";
    $("#results").innerHTML = `
      <div style="max-width:760px;margin:0 auto">
        <div class="notice warn" role="status">
          <span class="badge warn">${icon("alert")} Not answered</span>
          <h3>${esc(titles[reason.code] || "I can’t answer that from the handbooks.")}</h3>
          <p>${esc(reason.message || "")}</p>
          ${reason.detail ? `<p class="muted">${esc(reason.detail)}</p>` : ""}
          ${missing}
          <div class="next-steps">
            <span><strong>Why no answer?</strong> This tool only answers when a handbook passage supports it, so it won’t guess.</span>
            <span><strong>What next?</strong> Try different words, pick a specific handbook above, or ask Student Services directly.</span>
          </div>
        </div>
        ${related}
      </div>`;
  }

  function renderClarify(r) {
    $("#results").innerHTML = `
      <div style="max-width:760px;margin:0 auto">
        <div class="notice info" role="status">
          <span class="badge info">${icon("help")} Needs a detail</span>
          <h3>${esc(r.message)}</h3>
          <p>“${esc(r.question)}” matches several unrelated sections, so any single answer would be a guess.</p>
          <div class="options">
            ${r.options
              .map(
                (o) => `<button type="button" class="option" data-ask="${esc(o.question)}" data-hb="${esc(o.handbook)}">
                  <span class="doc">${esc(o.handbook_title)} · ${esc(o.section)}</span>
                  <span class="heading">${esc(o.label)}</span>
                  <span class="snippet">${markSnippet(o.snippet)}</span>
                  <span class="arrow" aria-hidden="true">→</span>
                </button>`
              )
              .join("")}
          </div>
        </div>
      </div>`;
  }

  function renderSearch(r) {
    const scope = state.handbook ? ` in ${esc(handbookTitle(state.handbook))}` : "";
    if (!r.results.length) {
      $("#results").innerHTML = `<div class="empty">No sections match “${esc(r.query)}”${scope}.</div>`;
      return;
    }
    state.lastSearch = r.results;
    $("#results").innerHTML = `
      <p class="search-meta">${r.results.length} section${r.results.length > 1 ? "s" : ""} match “${esc(r.query)}”${scope}, best first.</p>
      <div class="search-list">${r.results.map((p) => sourceCard(p, { numbered: false })).join("")}</div>`;
  }

  // ------------------------------------------------------------------ hover links between sentences and sources

  function highlight(n, on) {
    $$(`.cite[data-n="${n}"]`).forEach((el) => el.classList.toggle("hl", on));
    $$(`.source[data-n="${n}"]`).forEach((el) => el.classList.toggle("hl", on));
    $$(".sent").forEach((s) => {
      if (s.dataset.cites.split(",").includes(String(n))) s.classList.toggle("hl", on);
    });
  }

  // ------------------------------------------------------------------ drawer

  function findPassage(id) {
    const r = state.last;
    const pools = [r?.citations, r?.related, state.lastSearch].filter(Boolean);
    for (const pool of pools) {
      const hit = pool.find((p) => String(p.id) === String(id));
      if (hit) return hit;
    }
    return null;
  }

  let lastFocus = null;
  function openDrawer(p) {
    lastFocus = document.activeElement;
    const quoted = (state.last?.sentences || [])
      .filter((s) => p.n && s.citations.includes(p.n))
      .map((s) => s.text);
    const body = paragraphs(p.text)
      .map((para) => {
        let html = esc(para);
        quoted.forEach((q) => {
          const e = esc(q);
          if (html.includes(e)) html = html.replace(e, `<span class="cited">${e}</span>`);
        });
        return `<p>${html}</p>`;
      })
      .join("");
    $("#drawer-doc").textContent = p.doc_title;
    $("#drawer-title").textContent = p.label;
    $("#drawer-body").innerHTML = body;
    $("#drawer-open").href = p.url;
    $("#drawer-backdrop").hidden = false;
    const d = $("#drawer");
    d.setAttribute("aria-hidden", "false");
    requestAnimationFrame(() => d.classList.add("open"));
    $("#drawer-close").focus();
  }

  function closeDrawer() {
    const d = $("#drawer");
    if (!d.classList.contains("open")) return;
    d.classList.remove("open");
    d.setAttribute("aria-hidden", "true");
    $("#drawer-backdrop").hidden = true;
    lastFocus?.focus?.();
  }

  // ------------------------------------------------------------------ handbooks + reader

  async function loadHandbooks() {
    if (state.handbooks.length) return state.handbooks;
    state.handbooks = await api("/handbooks");
    return state.handbooks;
  }

  async function renderHandbookList() {
    const grid = $("#hb-grid");
    grid.innerHTML = `<div class="card skeleton"><div class="sk h22"></div><div class="sk"></div></div>`.repeat(3);
    try {
      const books = await loadHandbooks();
      const sections = books.reduce((a, b) => a + b.sections, 0);
      $("#hb-summary").textContent = `${books.length} handbooks, ${sections} sections. Every answer links back to one of these.`;
      grid.innerHTML = books
        .map(
          (b) => `<a class="card hb-card" href="/read/${encodeURIComponent(b.slug)}" data-link>
            <span class="eyebrow" style="margin:0">${esc(b.institution || "")}</span>
            <h2>${esc(b.title)}</h2>
            ${b.audience ? `<span class="muted">${esc(b.audience)}</span>` : ""}
            <span class="meta"><span>${b.sections} sections</span>${b.updated ? `<span>Updated ${esc(b.updated)}</span>` : ""}${b.source_url ? "<span>Public web page</span>" : ""}</span>
          </a>`
        )
        .join("");
    } catch (err) {
      grid.innerHTML = `<div class="empty">Couldn’t load handbooks: ${esc(err.message)}</div>`;
    }
  }

  let readerObserver;
  async function openReader(slug, anchor) {
    const doc = $("#doc");
    $("#reader-back").textContent = state.cameFromAnswer ? "← Back to answer" : "← All handbooks";
    doc.innerHTML = `<div class="sk h22"></div><div class="sk"></div><div class="sk w80"></div>`;
    let d;
    try {
      d = await api("/handbooks/" + encodeURIComponent(slug));
    } catch (err) {
      doc.innerHTML = `<div class="empty">Couldn’t open this handbook: ${esc(err.message)}</div>`;
      return;
    }
    document.title = `${d.title} · Student Handbook Search`;
    $("#reader-doc-meta").textContent = d.institution || "";

    let html = `<h1>${esc(d.title)}</h1><p class="doc-meta">${[d.audience, d.updated && "Updated " + d.updated].filter(Boolean).map(esc).join(" · ")}${
      d.source_url ? ` · <a href="${esc(d.source_url)}" target="_blank" rel="noopener">Original page ↗</a>` : ""
    }</p>`;
    let toc = "";
    let currentSection = null;
    const seen = new Set();
    for (const s of d.sections) {
      if (s.section !== currentSection) {
        currentSection = s.section;
        if (s.section !== s.heading) {
          const id = "sec-" + s.anchor;
          html += `<h2 id="${esc(id)}">${esc(s.section)}</h2>`;
          toc += `<a class="l2" href="#${esc(id)}">${esc(s.section)}</a>`;
        }
      }
      const first = !seen.has(s.anchor);
      seen.add(s.anchor);
      const level = s.section === s.heading ? "l2" : "l3";
      if (first) toc += `<a class="${level}" href="#${esc(s.anchor)}" data-toc="${esc(s.anchor)}">${esc(s.heading)}</a>`;
      html += `<section ${first ? `id="${esc(s.anchor)}"` : ""} data-anchor="${esc(s.anchor)}">
        ${s.section !== s.heading || s.heading === "Overview" ? `<h3>${esc(s.heading)}<a class="anchor" href="#${esc(s.anchor)}" aria-label="Link to this section">#</a></h3>` : ""}
        ${paragraphs(s.text).map((p) => `<p>${esc(p)}</p>`).join("")}
      </section>`;
    }
    doc.innerHTML = html;
    $("#toc").innerHTML = toc;

    if (anchor) {
      const target = document.getElementById(anchor);
      if (target) {
        target.scrollIntoView({ block: "start" });
        $$(`section[data-anchor="${CSS.escape(anchor)}"]`).forEach((el) => {
          el.classList.add("target");
          setTimeout(() => el.classList.remove("target"), 2400);
        });
      }
    } else {
      window.scrollTo(0, 0);
    }

    readerObserver?.disconnect();
    readerObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (!e.isIntersecting) return;
          $$("#toc a").forEach((a) => a.classList.toggle("active", a.dataset.toc === e.target.dataset.anchor));
        });
      },
      { rootMargin: "-90px 0px -70% 0px" }
    );
    $$("#doc section[id]").forEach((s) => readerObserver.observe(s));
  }

  // ------------------------------------------------------------------ actions

  async function copyAnswer() {
    const r = state.last;
    if (!r) return;
    const sources = r.citations.map((c) => `[${c.n}] ${c.doc_title}: ${c.label} (${new URL(c.url, location.origin).href})`).join("\n");
    try {
      await navigator.clipboard.writeText(`${r.question}\n\n${r.answer}\n\nSources:\n${sources}`);
      toast("Answer and sources copied");
    } catch (_) {
      toast("Couldn’t copy to the clipboard");
    }
  }

  async function sendFeedback(btn) {
    const r = state.last;
    if (!r?.id) return;
    $$("[data-feedback]").forEach((b) => b.setAttribute("aria-pressed", String(b === btn)));
    try {
      await api("/feedback", { method: "POST", body: JSON.stringify({ question_id: r.id, helpful: btn.dataset.feedback === "1" }) });
      toast("Thanks for the feedback");
    } catch (_) {
      toast("Feedback couldn’t be saved");
    }
  }

  // ------------------------------------------------------------------ events

  function bind() {
    $("#ask-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const q = $("#q").value.trim();
      if (!q) { $("#q").focus(); return; }
      $("#q").blur();
      navigate(urlFor(q));
    });

    document.addEventListener("click", (e) => {
      const t = e.target;
      const link = t.closest("a[data-link]");
      if (link && !e.metaKey && !e.ctrlKey && !e.shiftKey && link.origin === location.origin) {
        e.preventDefault();
        state.cameFromAnswer = location.pathname === "/" && !!location.search && link.pathname.startsWith("/read/");
        navigate(link.pathname + link.search + link.hash);
        return;
      }
      const ask = t.closest("[data-ask]");
      if (ask) {
        if (ask.dataset.hb !== undefined && ask.classList.contains("option")) state.handbook = ask.dataset.hb;
        state.mode = "answer";
        $("#q").value = ask.dataset.ask;
        navigate(urlFor(ask.dataset.ask));
        return;
      }
      const seg = t.closest(".segmented button");
      if (seg) {
        state.mode = seg.dataset.mode;
        syncControls();
        const q = $("#q").value.trim();
        if (q) navigate(urlFor(q), { replace: true });
        else $("#q").focus();
        return;
      }
      const chip = t.closest("#handbook-filter .chip");
      if (chip) {
        state.handbook = chip.dataset.hb;
        syncControls();
        const q = $("#q").value.trim();
        if (q && location.search) navigate(urlFor(q), { replace: true });
        return;
      }
      const cite = t.closest(".answer-text .cite");
      if (cite) {
        e.preventDefault();
        const card = $(`.source[data-n="${cite.dataset.n}"]`);
        const p = card && findPassage(card.dataset.source);
        if (p) openDrawer(p);
        return;
      }
      const src = t.closest(".source");
      if (src) {
        const p = findPassage(src.dataset.source);
        if (p) openDrawer(p);
        return;
      }
      if (t.closest("[data-copy]")) return void copyAnswer();
      const fb = t.closest("[data-feedback]");
      if (fb) return void sendFeedback(fb);
      if (t.closest("[data-retry]")) return void route();
      if (t.closest("#clear-recent")) { localStorage.removeItem(RECENT_KEY); renderRecent(); return; }
      if (t.closest("#drawer-close") || t.id === "drawer-backdrop") return void closeDrawer();
      if (t.closest("#reader-back")) {
        e.preventDefault();
        if (state.cameFromAnswer) history.back();
        else navigate("/handbooks");
      }
    });

    document.addEventListener("mouseover", (e) => {
      const el = e.target.closest(".cite[data-n], .source[data-n]");
      if (el) highlight(el.dataset.n, true);
    });
    document.addEventListener("mouseout", (e) => {
      const el = e.target.closest(".cite[data-n], .source[data-n]");
      if (el) highlight(el.dataset.n, false);
    });

    document.addEventListener("keydown", (e) => {
      const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
      if (e.key === "Escape") {
        if ($("#drawer").classList.contains("open")) return closeDrawer();
        if (typing) { $("#q").value = ""; return; }
      }
      if (((e.key === "/" && !typing) || (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)))) {
        e.preventDefault();
        if ($("#view-ask").hidden) navigate("/");
        $("#q").focus();
        $("#q").select();
      }
      if (e.key === "ArrowUp" && document.activeElement === $("#q") && !$("#q").value) {
        const last = getRecent()[0];
        if (last) { e.preventDefault(); $("#q").value = last; }
      }
    });

    $("#theme-toggle").addEventListener("click", () => {
      const root = document.documentElement;
      const dark = root.dataset.theme
        ? root.dataset.theme === "dark"
        : matchMedia("(prefers-color-scheme: dark)").matches;
      root.dataset.theme = dark ? "light" : "dark";
      localStorage.setItem("shs-theme", root.dataset.theme);
    });

    window.addEventListener("popstate", route);
    window.addEventListener("scroll", () => $(".topbar").classList.toggle("scrolled", scrollY > 4), { passive: true });
  }

  // ------------------------------------------------------------------ boot

  async function boot() {
    bind();
    renderRecent();
    route();
    try {
      const [stats, books, suggestions] = await Promise.all([api("/stats"), loadHandbooks(), api("/suggestions")]);
      const pill = $("#mode-pill");
      pill.hidden = false;
      pill.className = "mode-pill " + (stats.mode === "llm" ? "llm" : "extractive");
      pill.textContent = stats.mode === "llm" ? "Claude · grounded" : "Extractive mode";
      pill.title = stats.mode === "llm"
        ? `Answers drafted by ${stats.model} and verified against ${stats.sections} handbook sections`
        : "No API key configured: answers quote handbook sentences directly";
      renderFilter();
      $("#suggestions").innerHTML = suggestions.map((s) => `<li><button type="button" data-ask="${esc(s)}">${esc(s)}</button></li>`).join("");
      void books;
    } catch (err) {
      toast("Can’t reach the API. Is the api service running?");
    }
  }

  boot();
})();
