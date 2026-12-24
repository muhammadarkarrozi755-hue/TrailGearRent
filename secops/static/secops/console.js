/* ============================================================
   TrailGear · Security Console — F2 (data nyata)
   Menggambar graf kategori dari /api/secops/summary dan mengalirkan
   peristiwa dari /api/secops/events. Tanpa dependensi, tanpa inline JS
   (aman terhadap CSP proyek).
   ============================================================ */

(function () {
  "use strict";

  var SVG_NS = "http://www.w3.org/2000/svg";
  var W = 960, H = 600;
  var NODE_W = 200, NODE_H = 58;

  var CAT_COLOR = {
    auth: "#1b5e20",
    rbac: "#a16207",
    pii: "#b3261e",
    admin: "#4b5563",
    payment: "#0e7490",
    business: "#7c4a03",
    integrity: "#0e7490",
    http: "#6b7280",
    other: "#6b7280"
  };

  var CAT_LABEL = {
    auth: "Autentikasi",
    rbac: "Kontrol Akses",
    pii: "Data Pribadi",
    admin: "Admin",
    payment: "Pembayaran",
    business: "Bisnis",
    integrity: "Integritas",
    http: "HTTP / CSRF",
    other: "Lain-lain"
  };

  var SEV_ORDER = ["critical", "high", "medium", "low", "info"];
  var SEV_LABEL = { critical: "Kritis", high: "Tinggi", medium: "Sedang", low: "Rendah", info: "Info" };
  var SEV_COLOR = { critical: "#b3261e", high: "#c2410c", medium: "#a16207", low: "#4d7c0f", info: "#64748b" };

  var boot = JSON.parse(document.getElementById("secops-bootstrap").textContent);
  var state = {
    summary: boot.summary,
    health: boot.health,
    seen: {},
    lastTs: null      // kursor waktu: hanya minta event yang lebih baru
  };

  // ------------------------------------------------------------- helpers
  function $(sel) { return document.querySelector(sel); }

  function el(name, attrs) {
    var node = document.createElementNS(SVG_NS, name);
    for (var key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) node.setAttribute(key, attrs[key]);
    }
    return node;
  }

  function fmt(n) { return Number(n || 0).toLocaleString("id-ID"); }

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // Pelaku: nama user > identifier yang dicoba > user#id > anonim.
  // Login yang gagal tidak punya user_id (2.120 dari 2.459 baris), tetapi
  // menyimpan `identifier` — yaitu username yang dicoba. Tanpa ini, seluruh
  // percobaan brute force tampil sebagai "anonim" dan tidak bisa ditindak.
  function actorLabel(event) {
    var actor = event.actor || {};
    if (actor.username) {
      return actor.username + (actor.role ? " (" + actor.role + ")" : "");
    }
    var identifier = event.attrs && event.attrs.identifier;
    if (identifier) {
      return String(identifier).replace(/^'+|'+$/g, "") + " · tak dikenal";
    }
    // Aplikasi menyimpan `identifier_hash` (bukan username) untuk sebagian
    // besar login gagal. Hash tetap berguna: ia stabil, sehingga percobaan
    // berulang terhadap akun yang sama bisa dikenali tanpa membuka identitas.
    var identifierHash = event.attrs && (event.attrs.identifier_hash || event.attrs.id_hash);
    if (identifierHash) {
      return "id#" + String(identifierHash).slice(0, 8) + " · hash";
    }
    if (actor.user_id) return "user#" + actor.user_id;
    return "anonim";
  }

  function actorShort(event) {
    return actorLabel(event).split(" · ")[0].split(" (")[0];
  }

  function clockText(date) {
    return [date.getHours(), date.getMinutes(), date.getSeconds()]
      .map(function (n) { return String(n).padStart(2, "0"); }).join(":");
  }

  // --------------------------------------------------------------- graf
  function layoutNodes(groups) {
    // Akar di atas, kategori menyebar per baris (3 kolom), tanpa busur radial.
    var nodes = [{ id: "root", x: 480, y: 52, tier: 0, cat: "integrity",
                   title: "AUDIT TRAIL", sub: "semua sumber", count: fmt(state.summary.totals.events) + " event" }];

    var cols = [250, 480, 710];
    groups.forEach(function (group, index) {
      var row = Math.floor(index / 3);
      nodes.push({
        id: group,
        x: cols[index % 3],
        y: 168 + row * 108,
        tier: row + 1,
        cat: group,
        title: (CAT_LABEL[group] || group).toUpperCase(),
        sub: group,
        count: fmt((state.summary.by_category || {})[group] || 0) + " event",
        empty: !(state.summary.by_category || {})[group]
      });
    });
    return nodes;
  }

  function orthogonalPath(from, to) {
    var x1 = from.x, y1 = from.y + NODE_H / 2;
    var x2 = to.x, y2 = to.y - NODE_H / 2;
    var mid = (y1 + y2) / 2;
    return "M " + x1 + " " + y1 + " L " + x1 + " " + mid +
           " L " + x2 + " " + mid + " L " + x2 + " " + y2;
  }

  function renderGraph() {
    var byCat = state.summary.by_category || {};
    var groups = Object.keys(byCat).filter(function (key) { return byCat[key] > 0; });
    groups.sort(function (a, b) { return byCat[b] - byCat[a]; });

    var nodes = layoutNodes(groups);
    var index = {};
    nodes.forEach(function (n) { index[n.id] = n; });

    var svg = $("#graph");
    svg.setAttribute("viewBox", "0 0 " + W + " " + H);
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    svg.textContent = "";

    var defs = el("defs");
    var marker = el("marker", {
      id: "arrow", viewBox: "0 0 10 10", refX: "9", refY: "5",
      markerWidth: "6", markerHeight: "6", orient: "auto-start-reverse"
    });
    marker.appendChild(el("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: "#9db39b" }));
    defs.appendChild(marker);
    svg.appendChild(defs);

    var scene = el("g", { id: "scene" });
    svg.appendChild(scene);
    var edgeLayer = el("g", { class: "edges" });
    var nodeLayer = el("g", { class: "nodes" });
    scene.appendChild(edgeLayer);
    scene.appendChild(nodeLayer);

    groups.forEach(function (group) {
      edgeLayer.appendChild(el("path", {
        d: orthogonalPath(index.root, index[group]),
        class: "edge",
        "marker-end": "url(#arrow)",
        "data-tier": String(index[group].tier)
      }));
    });

    nodes.forEach(function (node) {
      var group = el("g", {
        class: "node" + (node.empty ? " empty" : ""),
        "data-id": node.id,
        "data-tier": String(node.tier),
        transform: "translate(" + (node.x - NODE_W / 2) + "," + (node.y - NODE_H / 2) + ")"
      });

      group.appendChild(el("rect", {
        class: "node-box", x: 0, y: 0, width: NODE_W, height: NODE_H, rx: 9,
        fill: CAT_COLOR[node.cat] || "#6b7280"
      }));
      group.appendChild(el("rect", {
        x: 0, y: 9, width: 4, height: NODE_H - 18, rx: 2, fill: "#ffffff", opacity: "0.45"
      }));

      var title = el("text", { class: "node-title", x: 16, y: 23 });
      title.textContent = node.title;
      group.appendChild(title);

      var sub = el("text", { class: "node-sub", x: 16, y: 38 });
      sub.textContent = node.sub;
      group.appendChild(sub);

      var count = el("text", { class: "node-count", x: 16, y: 51 });
      count.textContent = node.count;
      group.appendChild(count);

      group.addEventListener("click", function () { openCard(node); });
      nodeLayer.appendChild(group);
    });

    $("#node-count").textContent = String(nodes.length);
    $("#edge-count").textContent = String(Math.max(nodes.length - 1, 0));
  }

  function openCard(node) {
    var card = $("#node-card");
    if (!card.hidden && card.getAttribute("data-for") === node.id) {
      card.hidden = true;
      card.removeAttribute("data-for");
      return;
    }

    var html = "<h3>" + escapeHtml(node.title) + "</h3><dl>";
    html += "<dt>Kategori</dt><dd>" + escapeHtml(node.id) + "</dd>";
    html += "<dt>Event</dt><dd>" + escapeHtml(node.count) + "</dd>";

    if (node.id !== "root") {
      var typeMap = state.summary.type_map || {};
      var types = Object.keys(typeMap)
        .filter(function (t) { return typeMap[t].category === node.id; })
        .sort(function (a, b) {
          return (state.summary.by_type[b] || 0) - (state.summary.by_type[a] || 0);
        })
        .slice(0, 3);
      types.forEach(function (t) {
        html += "<dt>" + escapeHtml(t) + "</dt><dd>" + fmt(state.summary.by_type[t]) + "</dd>";
      });
    } else {
      var facet = (state.summary.facets || {})[node.id] || {};
      var topIp = Object.keys(facet.ips || {})[0];
      var topActor = Object.keys(facet.actors || {})[0];
      var topType = Object.keys(facet.types || {})[0];
      if (topIp) html += "<dt>IP utama</dt><dd>" + escapeHtml(topIp) + " (" + fmt(facet.ips[topIp]) + ")</dd>";
      if (topActor) html += "<dt>Pelaku</dt><dd>user#" + escapeHtml(topActor) + " (" + fmt(facet.actors[topActor]) + ")</dd>";
      if (topType) html += "<dt>Tipe</dt><dd>" + escapeHtml(topType) + "</dd>";
      var det = ((state.summary.detections || {}).by_category || {})[node.id] || 0;
      html += "<dt>Deteksi</dt><dd>" + fmt(det) + "</dd>";
    }
    html += "</dl><p class=\"card-note\">Jumlah event mentah — bukan jumlah deteksi.</p>";

    card.innerHTML = html;
    card.hidden = false;
    card.setAttribute("data-for", node.id);
  }

  // ------------------------------------------------------------- panel
  function renderHealth() {
    var sources = state.health.sources || [];
    var chips = $("#source-chips");
    chips.textContent = "";

    sources.forEach(function (src) {
      var status = src.status || "ok";
      var chip = document.createElement("span");
      chip.className = "chip " + (status === "ok" ? "chip-ok" : status === "degraded" ? "chip-deg" : "chip-down");
      var detail = src.rows_total ? fmt(src.rows_total) + " baris"
        : src.size_bytes ? fmt(src.size_bytes) + " B"
        : (src.error ? "error" : "");
      // health() mengirim kunci `source`; sebagian sumber memakai `name`.
      var label = src.name || src.source || "sumber";
      chip.innerHTML = "<i></i>" + escapeHtml(label) + (detail ? " · " + escapeHtml(detail) : "");
      chip.title = JSON.stringify(src);
      chips.appendChild(chip);
    });

    // Status sumber HTTP (F3) — dulu teksnya di-hardcode "belum aktif (F3)"
    // sehingga console berbohong saat telemetri justru hidup. Ambil dari
    // `availability.http` + baris yang dilaporkan sumber, jangan menebak.
    var avail = state.health.availability || {};
    var httpSrc = null;
    sources.forEach(function (src) { if (src.kind === "http") { httpSrc = src; } });
    var httpDd = $("#http-status");
    if (httpDd) {
      if (avail.http) {
        httpDd.textContent = "aktif" +
          (httpSrc && httpSrc.rows_total != null ? " · " + fmt(httpSrc.rows_total) + " baris" : "");
        httpDd.className = "ok";
      } else if (httpSrc && httpSrc.error) {
        httpDd.textContent = httpSrc.error;
        httpDd.className = "pending";
      } else {
        httpDd.textContent = "nonaktif (SECOPS_TELEMETRY=0)";
        httpDd.className = "pending";
      }
      httpDd.title = httpSrc ? JSON.stringify(httpSrc) : "";
    }

    var up = sources.filter(function (s) { return s.status === "ok"; }).length;
    $("#engine").className = "engine" + (up === 0 ? " engine-down" : "");
    $("#engine .engine-label").textContent = "SUMBER: " + up + "/" + sources.length;
    $("#feed-tag").textContent = up > 0 ? "LIVE" : "TERPUTUS";
  }

  function renderSummary() {
    var s = state.summary;
    $("#total-events").textContent = fmt(s.totals.events) + " EVENT";
    $("#window-tag").textContent = s.window_hours + " JAM";
    renderFacets();
    renderDetections();

    $("#range-value").textContent = s.window_hours + " jam s.d. " +
      (s.as_of ? s.as_of.replace("T", " ").replace("Z", "") + " UTC" : "—");

    var list = $("#sev-list");
    list.textContent = "";
    var bySev = s.by_severity || {};
    var total = 0;
    SEV_ORDER.forEach(function (sev) { total += bySev[sev] || 0; });

    SEV_ORDER.forEach(function (sev) {
      var count = bySev[sev] || 0;
      var li = document.createElement("li");
      var pct = total ? Math.round((count / total) * 100) : 0;
      li.innerHTML =
        '<span class="dot" style="background:' + SEV_COLOR[sev] + '"></span>' +
        '<span class="name">' + SEV_LABEL[sev] + "</span>" +
        '<span class="n">' + fmt(count) + ' <small class="pct">' + pct + "%</small></span>";
      list.appendChild(li);
    });
  }

  function renderFacets() {
    var summary = state.summary || {};
    var ips = Object.keys(summary.top_ips || {}).slice(0, 5);
    var ipList = $("#top-ips");
    ipList.textContent = "";
    if (!ips.length) {
      ipList.innerHTML = '<li class="facet-empty">tidak ada data</li>';
    }
    ips.forEach(function (ip) {
      var li = document.createElement("li");
      li.innerHTML = "<span>" + escapeHtml(ip) + '</span><span class="n">' + fmt(summary.top_ips[ip]) + "</span>";
      ipList.appendChild(li);
    });

    var actors = (summary.top_actors || []).slice(0, 5);
    var actorList = $("#top-actors");
    actorList.textContent = "";
    if (!Array.isArray(actors) || !actors.length) {
      actorList.innerHTML = '<li class="facet-empty">tidak ada data</li>';
    } else {
      actors.forEach(function (row) {
        var li = document.createElement("li");
        var label = row.username ? row.username : "user#" + row.user_id;
        li.innerHTML = "<span>" + escapeHtml(label) + '</span><span class="n">' + fmt(row.count) + "</span>";
        actorList.appendChild(li);
      });
    }
  }

  function renderDetections() {
    var report = (state.summary && state.summary.detections) || {};
    var items = report.detections || [];
    var list = $("#detection-list");
    list.textContent = "";

    if (!items.length) {
      list.innerHTML = '<li class="facet-empty" style="padding:12px 14px">' +
        "tidak ada temuan pada jendela ini</li>";
    }

    items.slice(0, 20).forEach(function (det) {
      var li = document.createElement("li");
      var when = det.last_ts ? prettyTime(det.last_ts) : "--:--";
      // key_label sudah diresolusi server (user#299 -> "admin1", ip:1.2.3.4 -> "1.2.3.4").
      var who = String(det.key_label || det.key || "").slice(0, 32);
      var kindIcon = det.key_kind === "user" ? "\u{1F464}" : det.key_kind === "ip" ? "\u{1F310}" : "\u{2022}";
      var evidence = det.evidence || [];
      var shown = evidence.slice(0, 3).map(shortEvidence).join(" · ");
      var more = evidence.length > 3 ? " +" + (evidence.length - 3) + " lagi" : "";

      var sevClass = String(det.severity || "info").replace(/[^a-z0-9_-]/gi, "");
      var sevShort = escapeHtml(String(det.severity || "info").slice(0, 8).toUpperCase());

      li.innerHTML =
        '<span class="sev sev-' + sevClass + '">' + sevShort + "</span>" +
        '<span class="what">' + escapeHtml(det.title) +
        '<small class="meta">' + escapeHtml(det.rule_id) + " · " + kindIcon + " " + escapeHtml(who) +
        " · " + fmt(det.count) + " event · jendela " + fmt(Math.round((det.window_s || 0) / 60)) + "m" +
        "</small>" +
        (det.detail ? '<small class="detail">' + escapeHtml(det.detail) + "</small>" : "") +
        (evidence.length
          ? '<small class="ev">bukti ' + fmt(evidence.length) + ": " + escapeHtml(shown) + more + "</small>"
          : '<small class="ev ev-none">tanpa sampel bukti</small>') +
        "</span>" +
        '<span class="when">' + escapeHtml(when) + "</span>";

      // Tooltip tetap ada sebagai jalur lengkap (semua bukti), bukan satu-satunya.
      li.title = (det.detail || "") + "\nkeyakinan: " + det.confidence +
                 " · jendela: " + det.window_s + "s\nbukti: " + evidence.join(", ");
      list.appendChild(li);
    });

    $("#det-count").textContent = fmt(items.length);
    $("#det-foot").textContent =
      "rule aktif: " + (report.rules_evaluated || []).length + " · " +
      (report.duplicates_collapsed ? "duplikat dirapatkan: " + fmt(report.duplicates_collapsed) + " · " : "") +
      "skor memakai peluruhan 12 jam";

    var score = Number(report.score || 0);
    $("#risk-score").textContent = score.toFixed(1);
    $("#risk-marker").style.left = Math.min(100, Math.max(0, score / 2)) + "%";
    $("#risk-note").innerHTML = "Dihitung dari <em>" + fmt(items.length) +
      " deteksi</em> berbobot severity × keyakinan, diluruhkan per 12 jam — bukan dari jumlah event.";
  }

  // -------------------------------------------------------------- feed
  function prettyTime(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "--:--:--";
    return clockText(d);
  }

  // Status pemindaian pola — TIGA keadaan yang tidak boleh disamakan
  // (lihat secops/models.py):
  //   signals === null  -> belum diperiksa  (JANGAN tampilkan sebagai aman)
  //   signals === []    -> sudah dipindai, bersih
  //   signals.length>0  -> pola terdeteksi
  function signalsBadge(event) {
    var attrs = event.attrs || {};
    if (!Object.prototype.hasOwnProperty.call(attrs, "signals")) return "";
    var sig = attrs.signals;

    if (sig === null || typeof sig === "undefined") {
      return ' <span class="sig sig-none" title="Request ini tidak punya payload untuk dipindai — belum diperiksa, bukan aman">belum diperiksa</span>';
    }
    if (!Array.isArray(sig) || sig.length === 0) {
      return ' <span class="sig sig-clean" title="Sudah dipindai: tidak ada pola injeksi">bersih</span>';
    }
    var names = escapeHtml(sig.join(", "));
    return ' <span class="sig sig-hit" title="Pola terdeteksi: ' + names + '">&#9873; ' +
      sig.length + " pola</span>";
  }

  // "log:security.log:2026-12-16T04:39:34.471000+00:00:4992baa214"
  // -> "log 11:39:34 4992ba" (jam lokal, cukup untuk mencari di berkas).
  function shortEvidence(uid) {
    var parts = String(uid).split(":");
    var kind = parts[0] || "?";
    var stamp = null;
    for (var i = parts.length - 1; i >= 0; i--) {
      if (/^\d{4}-\d{2}-\d{2}T/.test(parts[i])) { stamp = parts[i]; break; }
    }
    var code = parts[parts.length - 1].slice(0, 6);
    return kind + (stamp ? " " + prettyTime(stamp) : "") + (code && code !== kind ? " " + code : "");
  }

  function addEvent(event) {
    if (state.seen[event.uid]) return;
    state.seen[event.uid] = true;

    var term = $("#term");
    var row = document.createElement("div");
    row.className = "row";
    var level = event.severity === "critical" ? "crit"
      : event.severity === "high" ? "warn"
      : event.severity === "medium" ? "warn" : "info";
    // `label` dari server = kalimat aksi ("Gagal login (kredensial salah)").
    // Kode mentah tetap ada di tooltip agar bisa dipakai saat mencari di log.
    var action = event.label || event.event_type;
    row.title = event.event_type + (event.status ? " · status " + event.status : "");
    row.innerHTML =
      '<span class="t">' + escapeHtml(prettyTime(event.ts)) + "</span>" +
      '<span class="l-' + level + '">[' + escapeHtml(action) + "]</span>" +
      "<span>" + escapeHtml(actorLabel(event)) +
      (event.network && event.network.ip ? " · " + escapeHtml(event.network.ip) : "") +
      (event.message ? " · " + escapeHtml(String(event.message).slice(0, 60)) : "") +
      signalsBadge(event) + "</span>";
    term.appendChild(row);

    while (term.children.length > 80) term.removeChild(term.firstChild);
    term.scrollTop = term.scrollHeight;
    $("#feed-count").textContent = fmt(Object.keys(state.seen).length) + " event";
  }

  function fetchEvents() {
    // Kursor `since` mencegah pengiriman ulang seluruh umpan tiap 5 detik
    // (payload 60 event ~33 KB; dengan kursor biasanya hanya beberapa ratus B).
    var url = boot.endpoints.events + "?limit=60";
    if (state.lastTs) url += "&since=" + encodeURIComponent(state.lastTs);

    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (res) { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
      .then(function (data) {
        $("#feed-error").hidden = true;
        var events = data.events || [];
        events.slice().reverse().forEach(addEvent);
        if (events.length) {
          var newest = events[0].ts;   // API mengurutkan terbaru lebih dulu
          if (!state.lastTs || newest > state.lastTs) state.lastTs = newest;
        }
      })
      .catch(function (err) {
        var box = $("#feed-error");
        box.hidden = false;
        box.textContent = "gagal memuat: " + err.message;
      });
  }

  function fetchHealth() {
    fetch(boot.endpoints.health, { headers: { Accept: "application/json" } })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        state.health = { sources: data.sources || [], availability: data.availability || {} };
        renderHealth();
      })
      .catch(function () { /* biarkan status terakhir */ });
  }

  function fetchSummary() {
    fetch(boot.endpoints.summary + "?hours=" + (state.summary.window_hours || 24))
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (!data.ok) return;
        state.summary = data;
        renderSummary();
        renderGraph();
      })
      .catch(function () { /* agregat lama tetap ditampilkan */ });
  }

  // -------------------------------------------------------------- tema
  var THEME_KEY = "secops-theme";

  function applyTheme(theme) {
    var dark = theme === "dark";
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    var btn = $("#theme-toggle");
    if (btn) {
      btn.setAttribute("aria-pressed", dark ? "true" : "false");
      var label = btn.querySelector(".theme-label");
      if (label) label.textContent = dark ? "Terang" : "Gelap";
    }
    try { localStorage.setItem(THEME_KEY, theme); } catch (err) { /* mode privat */ }
  }

  function initTheme() {
    var stored = null;
    try { stored = localStorage.getItem(THEME_KEY); } catch (err) { stored = null; }
    applyTheme(stored || "light");
    var btn = $("#theme-toggle");
    if (btn) {
      btn.addEventListener("click", function () {
        applyTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark");
      });
    }
  }

  // ---------------------------------------------------------- toolbar
  function wireToolbar() {
    var scale = 1;
    function applyScale() {
      var scene = $("#scene");
      if (!scene) return;
      scene.setAttribute("transform", "translate(" + (W - W * scale) / 2 + " " +
                         (H - H * scale) / 2 + ") scale(" + scale + ")");
    }

    document.querySelectorAll("[data-action]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var action = btn.getAttribute("data-action");
        if (action === "zoom-in") scale = Math.min(1.6, scale + 0.1);
        else if (action === "zoom-out") scale = Math.max(0.6, scale - 0.1);
        else if (action === "fit") scale = 1;
        else if (action === "collapse") {
          var collapsed = !$("#canvas").classList.contains("collapsed");
          $("#canvas").classList.toggle("collapsed", collapsed);
          btn.setAttribute("aria-pressed", collapsed ? "true" : "false");
          return;
        } else if (action === "theme") { return; }
        applyScale();
      });
    });

    var refresh = $("#refresh-btn");
    if (refresh) {
      refresh.addEventListener("click", function () {
        fetchSummary();
        fetchHealth();
        fetchEvents();
      });
    }
  }

  // ------------------------------------------------------------- init
  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    renderHealth();
    renderSummary();
    renderGraph();
    wireToolbar();

    var tick = function () {
      var text = clockText(new Date());
      $("#clock").textContent = text;
      $("#stamp-time").textContent = text;
    };
    tick();
    setInterval(tick, 1000);

    fetchEvents();
    setInterval(fetchEvents, 5000);
    setInterval(fetchHealth, 15000);
    setInterval(fetchSummary, 30000);
  });
})();
