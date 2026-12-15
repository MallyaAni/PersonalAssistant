/* AniOS documentation site behaviour: the mobile navigation drawer, search
   (header quick search and the full results page), section anchors, the
   table-of-contents highlight, chapter keyboard navigation, and the
   full-screen diagram viewer. No dependencies; every feature degrades to
   plain links when scripting is off. */
(function () {
  "use strict";
  var root = document.documentElement.getAttribute("data-root") || "";

  // Reports whether a key event started inside a text field, so shortcuts never steal typing.
  function isTyping(el) {
    return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
  }

  // Escapes text for safe insertion into HTML.
  function esc(s) {
    return String(s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }

  // Opens and closes the sidebar drawer on narrow screens.
  function setupDrawer() {
    var btn = document.querySelector(".menu-btn");
    var scrim = document.querySelector(".scrim");
    if (!btn) return;
    function close() {
      document.body.classList.remove("nav-open");
      btn.setAttribute("aria-expanded", "false");
    }
    btn.addEventListener("click", function () {
      var open = document.body.classList.toggle("nav-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        var a = document.querySelector(".sidebar a.on") || document.querySelector(".sidebar a");
        if (a) a.focus();
      }
    });
    if (scrim) scrim.addEventListener("click", close);
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  }

  // ---------------------------------------------------------------- search
  var indexPromise = null;

  // Fetches the search index once and shares it between both search surfaces.
  function loadIndex() {
    if (!indexPromise) {
      indexPromise = fetch(root + "search-index.json").then(function (r) { return r.json(); });
    }
    return indexPromise;
  }

  // Splits a query into lower-case terms.
  function terms(q) {
    return q.toLowerCase().split(/\s+/).filter(Boolean);
  }

  // Escapes a term for use inside a regular expression.
  function reEsc(w) {
    return w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  // Builds a matcher for a term at the start of a word, so "lease" finds "leased" but not "release".
  function wordStart(w) {
    return new RegExp("(?:^|[^a-z0-9])" + reEsc(w), "g");
  }

  // Counts word-start occurrences of a term, capped, so long documents do not drown short ones.
  function count(hay, re) {
    var n = 0;
    re.lastIndex = 0;
    while (n < 6 && re.exec(hay)) n++;
    return n;
  }

  // Scores one entry: every term must start a word somewhere; titles beat headings beat body text.
  function score(d, res) {
    if (d._t === undefined) {
      d._t = d.t.toLowerCase();
      d._h = ((d.h || "") + " " + (d.x || "")).toLowerCase();
      d._b = (d.b || "").toLowerCase();
    }
    var s = 0;
    for (var i = 0; i < res.length; i++) {
      var re = res[i], hit = false;
      re.lastIndex = 0;
      if (re.test(d._t)) { s += 14; hit = true; }
      re.lastIndex = 0;
      if (re.test(d._h)) { s += 5; hit = true; }
      var c = count(d._b, re);
      if (c) { s += 1 + c; hit = true; }
      if (!hit) return 0;
    }
    return s + (d.w || 0);
  }

  // Returns matching entries, best first.
  function search(idx, q) {
    var ts = terms(q);
    if (!ts.length) return [];
    var matchers = ts.map(wordStart), res = [];
    idx.forEach(function (d) {
      var s = score(d, matchers);
      if (s > 0) res.push([s, d]);
    });
    res.sort(function (a, b) { return b[0] - a[0]; });
    return res.map(function (r) { return r[1]; });
  }

  // Wraps each query term in <mark> where it starts a word, after escaping the text.
  function highlight(text, ts) {
    var out = esc(text);
    ts.forEach(function (w) {
      if (w.length < 2 || /^(amp|lt|gt|quot)$/.test(w)) return;
      var re = new RegExp("(^|[^A-Za-z0-9])(" + reEsc(w) + ")", "ig");
      out = out.replace(re, "$1<mark>$2</mark>");
    });
    return out;
  }

  // Picks the passage around the first word-start match as a result snippet.
  function snippet(d, ts) {
    var b = d.b || "", lb = b.toLowerCase(), at = -1;
    ts.forEach(function (w) {
      var m = wordStart(w).exec(lb);
      var j = m ? m.index + m[0].length - w.length : -1;
      if (j >= 0 && (at < 0 || j < at)) at = j;
    });
    if (at < 0) return d.x || "";
    var start = Math.max(0, at - 70), end = Math.min(b.length, at + 170);
    return (start > 0 ? "…" : "") + b.slice(start, end) + (end < b.length ? "…" : "");
  }

  // Wires the header search box: live results, arrow-key selection, and the "/" shortcut.
  function setupQuickSearch() {
    var input = document.getElementById("q"), pop = document.getElementById("search-pop");
    if (!input || !pop) return;
    var sel = -1, items = [];
    function render(q) {
      loadIndex().then(function (idx) {
        if (input.value !== q) return;
        var ts = terms(q);
        if (!ts.length) { pop.hidden = true; items = []; return; }
        var hits = search(idx, q).slice(0, 8);
        var out = hits.map(function (d) {
          return '<a href="' + root + d.u + '"><span class="k">' + esc(d.k) + "</span>" + highlight(d.t, ts) +
            '<span class="x">' + esc(snippet(d, ts)) + "</span></a>";
        }).join("");
        if (!hits.length) out = '<div class="none">No matches for “' + esc(q) + "”.</div>";
        out += '<a class="all" href="' + root + "search.html?q=" + encodeURIComponent(q) + '">All results for “' + esc(q) + "” →</a>";
        pop.innerHTML = out;
        pop.hidden = false;
        sel = -1;
        items = Array.prototype.slice.call(pop.querySelectorAll("a"));
      });
    }
    input.addEventListener("focus", function () {
      loadIndex();
      if (input.value) render(input.value);
    });
    input.addEventListener("input", function () { render(input.value); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        if (!items.length) return;
        e.preventDefault();
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        items.forEach(function (a, i) { a.classList.toggle("sel", i === sel); });
        items[sel].scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter") {
        e.preventDefault();
        var q = input.value.trim();
        if (sel >= 0 && items[sel]) location.href = items[sel].href;
        else if (q) location.href = root + "search.html?q=" + encodeURIComponent(q);
      } else if (e.key === "Escape") {
        pop.hidden = true;
        input.blur();
      }
    });
    document.addEventListener("click", function (e) {
      if (!pop.contains(e.target) && e.target !== input) pop.hidden = true;
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "/" && !isTyping(e.target) && !document.querySelector("dialog[open]")) {
        e.preventDefault();
        input.focus();
        input.select();
      }
    });
  }

  // Renders the full results page from ?q= and keeps the address in step with the box.
  function setupSearchPage() {
    var box = document.getElementById("s-input"), out = document.getElementById("s-results");
    if (!box || !out) return;
    box.value = new URLSearchParams(location.search).get("q") || "";
    function run() {
      var q = box.value.trim(), ts = terms(q);
      history.replaceState(null, "", q ? "?q=" + encodeURIComponent(q) : location.pathname);
      if (!ts.length) {
        out.innerHTML = '<p class="s-count">Search every chapter, diagram, decision record, and document.</p>';
        return;
      }
      loadIndex().then(function (idx) {
        if (box.value.trim() !== q) return;
        var hits = search(idx, q);
        out.innerHTML = '<p class="s-count">' + hits.length + " result" + (hits.length === 1 ? "" : "s") + "</p>" +
          hits.slice(0, 200).map(function (d) {
            return '<div class="s-hit"><a href="' + root + d.u + '">' + highlight(d.t, ts) + '</a><span class="k">' +
              esc(d.k) + "</span><p>" + highlight(snippet(d, ts), ts) + "</p></div>";
          }).join("");
      });
    }
    box.addEventListener("input", run);
    run();
    box.focus();
  }

  // Adds a hover link to every section heading so a section can be shared by URL.
  function setupAnchors() {
    document.querySelectorAll(".doc h2[id], .doc h3[id]").forEach(function (h) {
      var a = document.createElement("a");
      a.className = "anchor";
      a.href = "#" + h.id;
      a.setAttribute("aria-label", "Link to this section");
      a.textContent = "#";
      h.appendChild(a);
    });
  }

  // Highlights the table-of-contents entry for the section being read.
  function setupToc() {
    var links = Array.prototype.slice.call(document.querySelectorAll(".toc a[href^='#']"));
    if (!links.length) return;
    var pairs = [];
    links.forEach(function (a) {
      var h = document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)));
      if (h) pairs.push([h, a]);
    });
    if (!pairs.length) return;
    function update() {
      var line = 120, current = pairs[0];
      for (var i = 0; i < pairs.length; i++) {
        if (pairs[i][0].getBoundingClientRect().top <= line) current = pairs[i];
        else break;
      }
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) current = pairs[pairs.length - 1];
      links.forEach(function (a) { a.classList.remove("on"); });
      current[1].classList.add("on");
    }
    var ticking = false;
    window.addEventListener("scroll", function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () { ticking = false; update(); });
    }, { passive: true });
    update();
  }

  // Moves between chapters with the left and right arrow keys.
  function setupPager() {
    var prev = document.querySelector('link[rel="prev"]'), next = document.querySelector('link[rel="next"]');
    if (!prev && !next) return;
    document.addEventListener("keydown", function (e) {
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || isTyping(e.target)) return;
      if (document.querySelector("dialog[open]") || document.body.classList.contains("nav-open")) return;
      if (e.key === "ArrowLeft" && prev) location.href = prev.href;
      else if (e.key === "ArrowRight" && next) location.href = next.href;
    });
  }

  // ---------------------------------------------------------------- viewer
  // Builds the full-screen diagram viewer: wheel or pinch to zoom at the pointer, drag to pan.
  function setupViewer() {
    var figs = document.querySelectorAll("[data-viewer]");
    if (!figs.length || !window.HTMLDialogElement) return;
    var dlg = document.createElement("dialog");
    dlg.className = "viewer";
    dlg.setAttribute("aria-label", "Diagram viewer");
    dlg.innerHTML =
      '<div class="v-bar"><strong class="v-title"></strong>' +
      '<button type="button" class="btn" data-a="out" aria-label="Zoom out">−</button>' +
      '<span class="v-zoom" aria-live="polite">100%</span>' +
      '<button type="button" class="btn" data-a="in" aria-label="Zoom in">+</button>' +
      '<button type="button" class="btn" data-a="fit">Fit</button>' +
      '<button type="button" class="btn" data-a="one">100%</button>' +
      '<a class="btn v-open" target="_blank" rel="noopener">Open SVG</a>' +
      '<button type="button" class="btn primary" data-a="close">Close</button></div>' +
      '<div class="v-stage"><img alt="" draggable="false"></div>' +
      '<div class="v-hint">Scroll or pinch to zoom · drag to pan · 0 to fit · Esc to close</div>';
    document.body.appendChild(dlg);
    if (window.matchMedia && window.matchMedia("(pointer: coarse)").matches) {
      dlg.querySelector(".v-hint").textContent = "Pinch to zoom \u00b7 drag to pan";
    }
    var stage = dlg.querySelector(".v-stage"), img = stage.querySelector("img");
    var zoomLabel = dlg.querySelector(".v-zoom"), hint = dlg.querySelector(".v-hint");
    var st = { s: 1, x: 0, y: 0, w: 1200, h: 800 }, MIN = 0.04, MAX = 8, opener = null, hintTimer = 0;

    function apply() {
      img.style.width = st.w * st.s + "px";
      img.style.height = st.h * st.s + "px";
      img.style.transform = "translate(" + st.x + "px," + st.y + "px)";
      zoomLabel.textContent = Math.round(st.s * 100) + "%";
    }
    function fit() {
      var r = stage.getBoundingClientRect(), pad = 28;
      var s = Math.min((r.width - pad * 2) / st.w, (r.height - pad * 2) / st.h);
      st.s = Math.max(MIN, Math.min(s, 2));
      st.x = (r.width - st.w * st.s) / 2;
      st.y = (r.height - st.h * st.s) / 2;
      apply();
    }
    function zoomAt(f, cx, cy) {
      var ns = Math.max(MIN, Math.min(MAX, st.s * f));
      f = ns / st.s;
      st.x = cx - (cx - st.x) * f;
      st.y = cy - (cy - st.y) * f;
      st.s = ns;
      apply();
    }
    function center() {
      var r = stage.getBoundingClientRect();
      return [r.width / 2, r.height / 2];
    }
    function open(src, title, from) {
      opener = from;
      dlg.querySelector(".v-title").textContent = title;
      dlg.querySelector(".v-open").href = src;
      img.alt = title;
      var probe = new Image();
      probe.onload = function () {
        st.w = probe.naturalWidth || 1200;
        st.h = probe.naturalHeight || 800;
        img.src = src;
        dlg.showModal();
        hint.classList.remove("gone");
        clearTimeout(hintTimer);
        hintTimer = setTimeout(function () { hint.classList.add("gone"); }, 3500);
        requestAnimationFrame(fit);
      };
      probe.onerror = function () { location.href = src; };
      probe.src = src;
    }

    var pts = {}, last = null, pinch = null;
    stage.addEventListener("pointerdown", function (e) {
      stage.setPointerCapture(e.pointerId);
      pts[e.pointerId] = [e.clientX, e.clientY];
      last = [e.clientX, e.clientY];
      pinch = null;
      stage.classList.add("drag");
    });
    stage.addEventListener("pointermove", function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = [e.clientX, e.clientY];
      var ids = Object.keys(pts), r = stage.getBoundingClientRect();
      if (ids.length >= 2) {
        var a = pts[ids[0]], b = pts[ids[1]];
        var d = Math.hypot(a[0] - b[0], a[1] - b[1]);
        var mx = (a[0] + b[0]) / 2 - r.left, my = (a[1] + b[1]) / 2 - r.top;
        if (pinch && pinch.d > 0) {
          zoomAt(d / pinch.d, mx, my);
          st.x += mx - pinch.mx;
          st.y += my - pinch.my;
          apply();
        }
        pinch = { d: d, mx: mx, my: my };
      } else if (last) {
        st.x += e.clientX - last[0];
        st.y += e.clientY - last[1];
        last = [e.clientX, e.clientY];
        apply();
      }
    });
    function up(e) {
      delete pts[e.pointerId];
      var ids = Object.keys(pts);
      last = ids.length ? pts[ids[0]] : null;
      pinch = null;
      if (!ids.length) stage.classList.remove("drag");
    }
    stage.addEventListener("pointerup", up);
    stage.addEventListener("pointercancel", up);
    stage.addEventListener("wheel", function (e) {
      e.preventDefault();
      var r = stage.getBoundingClientRect();
      var dy = e.deltaMode === 1 ? e.deltaY * 16 : e.deltaY;
      zoomAt(Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0016)), e.clientX - r.left, e.clientY - r.top);
    }, { passive: false });
    stage.addEventListener("dblclick", function (e) {
      var r = stage.getBoundingClientRect();
      zoomAt(e.shiftKey ? 0.5 : 2, e.clientX - r.left, e.clientY - r.top);
    });
    dlg.addEventListener("click", function (e) {
      var b = e.target.closest ? e.target.closest("[data-a]") : null;
      if (!b) return;
      var c = center(), a = b.getAttribute("data-a");
      if (a === "in") zoomAt(1.25, c[0], c[1]);
      else if (a === "out") zoomAt(0.8, c[0], c[1]);
      else if (a === "fit") fit();
      else if (a === "one") zoomAt(1 / st.s, c[0], c[1]);
      else if (a === "close") dlg.close();
    });
    dlg.addEventListener("keydown", function (e) {
      var c = center(), k = e.key, step = 80;
      if (k === "+" || k === "=") zoomAt(1.25, c[0], c[1]);
      else if (k === "-" || k === "_") zoomAt(0.8, c[0], c[1]);
      else if (k === "0") fit();
      else if (k === "1") zoomAt(1 / st.s, c[0], c[1]);
      else if (k === "ArrowLeft") { st.x += step; apply(); }
      else if (k === "ArrowRight") { st.x -= step; apply(); }
      else if (k === "ArrowUp") { st.y += step; apply(); }
      else if (k === "ArrowDown") { st.y -= step; apply(); }
      else return;
      e.preventDefault();
    });
    window.addEventListener("resize", function () { if (dlg.open) fit(); });
    dlg.addEventListener("close", function () {
      img.removeAttribute("src");
      if (opener) opener.focus();
    });
    Array.prototype.forEach.call(figs, function (fig) {
      var src = fig.getAttribute("data-src"), title = fig.getAttribute("data-title") || "Diagram";
      Array.prototype.forEach.call(fig.querySelectorAll("[data-open]"), function (el) {
        el.addEventListener("click", function (e) {
          if (e.metaKey || e.ctrlKey || e.shiftKey || e.button === 1) return;
          e.preventDefault();
          open(src, title, el);
        });
      });
    });
  }

  // Runs every feature once the document is ready.
  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }
  // Toggles presentation mode with the header button or P; the choice carries across pages.
  function setupPresent() {
    var btn = document.querySelector(".present-btn"), docEl = document.documentElement;
    function set(on) {
      docEl.classList.toggle("present", on);
      if (btn) btn.setAttribute("aria-pressed", on ? "true" : "false");
      try { localStorage.setItem("anios-present", on ? "1" : "0"); } catch (e) { /* private mode */ }
    }
    if (btn) {
      btn.setAttribute("aria-pressed", docEl.classList.contains("present") ? "true" : "false");
      btn.addEventListener("click", function () { set(!docEl.classList.contains("present")); });
    }
    document.addEventListener("keydown", function (e) {
      if (isTyping(e.target) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (document.querySelector("dialog.viewer[open]")) return;
      if (e.key === "p" || e.key === "P") set(!docEl.classList.contains("present"));
    });
  }

  ready(function () {
    setupPresent();
    setupDrawer();
    setupQuickSearch();
    setupSearchPage();
    setupAnchors();
    setupToc();
    setupPager();
    setupViewer();
  });
})();
