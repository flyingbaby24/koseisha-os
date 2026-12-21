/* Jinn Analytics. Only public catalog IDs and bounded, aggregate interactions are collected. */
(() => {
  "use strict";
  const endpoint = "https://events.jinn-project.com/v1/events";
  const hosts = [
    "www.jinn-project.com",
    "portfolio.jinn-project.com",
    "rights.jinn-project.com",
    "store.jinn-project.com",
  ];
  if (
    !hosts.includes(location.hostname) ||
    navigator.globalPrivacyControl ||
    navigator.doNotTrack === "1" ||
    !crypto.randomUUID
  )
    return;
  if (window.jinnEventsInitialized) return;
  window.jinnEventsInitialized = true;
  const host = location.hostname,
    path =
      document.querySelector('meta[name="jinn-path"]')?.content || "/[other]";
  const uid = () => crypto.randomUUID(),
    now = () => Math.floor(Date.now() / 1000);
  function channel(raw) {
    try {
      const h = new URL(raw).hostname.toLowerCase();
      if (h === host) return "サイト内";
      if (hosts.includes(h)) return "サイト間移動";
      if (
        /(^|\.)(google\.[a-z.]+|bing\.com|yahoo\.[a-z.]+|duckduckgo\.com|baidu\.com)$/.test(
          h,
        )
      )
        return "検索エンジン";
      if (
        /(^|\.)(x\.com|t\.co|twitter\.com|instagram\.com|facebook\.com|youtube\.com|bsky\.app|reddit\.com)$/.test(
          h,
        )
      )
        return "SNS";
      if (
        /(^|\.)(chatgpt\.com|perplexity\.ai|claude\.ai|gemini\.google\.com)$/.test(
          h,
        )
      )
        return "AIサービス";
      return "外部サイト";
    } catch {
      return "参照元不明";
    }
  }
  function safeRef(raw) {
    try {
      const u = new URL(raw),
        h = u.hostname
          .toLowerCase()
          .replace(/^www\.(?!jinn-project\.com$)/, "");
      if (h === host && host !== "store.jinn-project.com") {
        try {
          const prev = JSON.parse(
            sessionStorage.getItem("jinn.previous") || "null",
          );
          if (
            prev &&
            now() - prev.at < 1200 &&
            [u.pathname, u.pathname.replace(/index\.html$/, "")].includes(
              prev.path,
            )
          )
            return h + prev.path;
        } catch {}
      }
      if (hosts.includes(h)) return h;
      if (
        [
          "google.com",
          "google.co.jp",
          "bing.com",
          "search.yahoo.co.jp",
          "duckduckgo.com",
          "baidu.com",
          "x.com",
          "t.co",
          "twitter.com",
          "instagram.com",
          "facebook.com",
          "youtube.com",
          "bsky.app",
          "reddit.com",
          "chatgpt.com",
          "perplexity.ai",
          "claude.ai",
          "gemini.google.com",
          "zenodo.org","note.com","chat.openai.com","copilot.microsoft.com",
          "doi.org",
          "github.com",
        ].includes(h)
      )
        return h;
    } catch {}
    return channel(raw);
  }
  const referrer = safeRef(document.referrer);
  if (path !== "/[other]" && host !== "store.jinn-project.com")
    try {
      sessionStorage.setItem(
        "jinn.previous",
        JSON.stringify({ path, at: now() }),
      );
    } catch {}
  function send(kind, content = "", seconds = 0, id = uid(), extra = {}) {
    const shop = host === "store.jinn-project.com";
    const route = location.pathname.replace(/\/$/, "") || "/";
    if (
      shop &&
      !["/", "/products/insole", "/products/zero-flat-insole"].includes(route)
    )
      return;
    const body = JSON.stringify({
      kind,
      content,
      path: shop ? route : path,
      seconds,
      id,
      time: now(),
      referrer,...extra,
    });
    const options = {
      method: "POST", body, headers: { "Content-Type": "text/plain" },
      credentials: "include", redirect: "error", referrerPolicy: "no-referrer", keepalive: true,
    };
    // A lost response may already have committed. A single retry uses the original UUID.
    const retry = () => setTimeout(() => fetch(endpoint, options).catch(() => {}), 1000);
    fetch(endpoint, options).then(response => {
      if (response.status === 503) retry();
    }, retry);
  }
  const archive = host === "www.jinn-project.com" && /^\/archive(?:\/|$)/.test(path);
  function archiveVisit() {
    if (!archive) return;
    try {
      const key = "jinn.archive.visit", at = now();
      let visit = JSON.parse(sessionStorage.getItem(key) || "null");
      if (!visit || at - visit.last >= 1200 || at - visit.start >= 1800) {
        visit = { start: at };
        send("ka_visit");
      }
      visit.last = at;
      sessionStorage.setItem(key, JSON.stringify(visit));
    } catch {}
  }
  function session() {
    archiveVisit();
    if (
      host === "store.jinn-project.com" &&
      !["/", "/products/insole", "/products/zero-flat-insole"].includes(
        location.pathname.replace(/\/$/, "") || "/",
      )
    )
      return;
    try {
      const key = "jinn.session.v1",
        n = now();
      let s = JSON.parse(sessionStorage.getItem(key) || "null");
      const fresh=!s || n - s.start >= 1800 || n - s.last >= 1200;
      if (fresh) {
        s = { start: n, last: n, id: uid() };
        send("session", "", 0, s.id);
      }
      s.last = n;
      sessionStorage.setItem(key, JSON.stringify(s));
      return fresh?"start":"within";
    } catch {return "unknown";}
  }
  function current() {
    return document.querySelector('meta[name="jinn-content"]')?.content || "";
  }
  // Only a published research card can supply a work ID. Never transmit the fragment itself.
  const card = host==="www.jinn-project.com" && path.startsWith("/research/") && location.hash
    ? document.getElementById(location.hash.slice(1)) : null;
  const work = card?.matches('[data-jinn-view="research"]') ? card.dataset.jinnContent : current();
  send("page_view", work||"",0,uid(),{arrival:session()||"unknown"});
  let shopRoute = location.pathname;
  addEventListener("jinn-store-route", () => {
    if (location.pathname !== shopRoute) {
      shopRoute = location.pathname;
      send("page_view","",0,uid(),{arrival:session()||"unknown"});
    }
  });
  if (host.startsWith("rights.")) send("rights");
  if (path.includes("/exhibition")) send("exhibition");
  let activeAt = performance.now(),
    lastInput = now();
  let interaction = false;
  for (const type of ["pointerdown", "keydown", "scroll"])
    addEventListener(
      type,
      (e) => {
        if (archive && !interaction && e.isTrusted && type !== "scroll") {
          interaction = true;
          archiveVisit();
          send("ka_interaction");
        }
        lastInput = now();
      },
      { passive: true },
    );
  function active() {
    const t = performance.now(),
      s = Math.floor((t - activeAt) / 1000);
    activeAt = t;
    if (!document.hidden && now() - lastInput < 60 && s > 0) {
      session();
      send("active", current(), Math.min(30, s));
    }
  }
  setInterval(active, 30000);
  document.addEventListener("visibilitychange", () => {
    activeAt = performance.now();
  });
  // Only fixed event names leave the guide. No text, coordinates, titles or work IDs.
  const guide = host === "www.jinn-project.com" &&
    ["/research/embedding/", "/research/embedding/index-ja.html"].includes(path);
  if (guide) {
    const seen = new Set();
    let pending = "", timer;
    // The middle of a tall section remains visible even after its title has passed.
    function observeChapter() {
      const centre = innerHeight / 2;
      const chapter = document.hidden ? "" : Array.from(
        document.querySelectorAll("#guide main > section[id^=ch]"),
      ).find((section) => {
        const rect = section.getBoundingClientRect();
        return rect.top <= centre && rect.bottom > centre;
      })?.id || "";
      if (chapter === pending) return;
      pending = chapter;
      clearTimeout(timer);
      if (!/^ch[1-6]$/.test(chapter) || seen.has(chapter)) return;
      timer = setTimeout(() => {
        observeChapter();
        if (pending !== chapter || seen.has(chapter)) return;
        seen.add(chapter);
        send("guide_chapter_" + chapter.slice(2));
      }, 650);
    }
    for (const name of ["load", "pageshow", "scroll", "resize"])
      addEventListener(name, observeChapter, { passive: true });
    document.addEventListener("visibilitychange", observeChapter);
    new ResizeObserver(observeChapter).observe(document.getElementById("guide"));
    observeChapter();
    function demo(e) {
      if (!e.isTrusted) return;
      const area = e.target.closest("#cloud, #converter, #retrieval, #lab, #story, #uses, #library");
      if (!area) return;
      const chapter = area.closest("section")?.id || "ch0";
      if (/^ch[0-5]$/.test(chapter)) send("guide_demo_" + chapter.slice(2));
    }
    document.addEventListener("click", (e) => {
      if (e.target.closest("button:not(:disabled),summary") && !e.target.closest("a")) demo(e);
    }, true);
    document.addEventListener("change", (e) => {
      if (e.target.matches("select,input[type=checkbox],input[type=range]")) demo(e);
    }, true);
    // One gesture, including a tap on a point, irrespective of pointermove frequency.
    document.addEventListener("auxclick", (e) => {
      const link = e.target.closest("a[href]");
      if (e.button === 1 && link?.origin === "https://thoughtmap.jinn-project.com")
        send(link.hash === "#research" ? "guide_map_research" : "guide_map_collection");
    }, true);
    const gestures = new Set();
    document.addEventListener("pointerdown", (e) => {
      if (e.isPrimary && e.button === 0 && e.target.matches("#guide canvas")) gestures.add(e.pointerId);
    }, true);
    document.addEventListener("pointercancel", (e) => gestures.delete(e.pointerId), true);
    document.addEventListener("pointerup", (e) => {
      if (gestures.delete(e.pointerId) && e.target.matches("#guide canvas")) demo(e);
    }, true);
  }
  let lastSearch = 0;
  function search() {
    if (now() - lastSearch >= 3) {
      lastSearch = now();
      send("search");
    }
  }
  document.addEventListener("submit", (e) => {
    const input = e.target.querySelector('input[type="search"],[name="q"]');
    if (input && (!archive || input.value.trim().length > 0)) search();
  });
  document.addEventListener("change", (e) => {
    if (!archive && e.target.matches('input[type="search"],#search')) search();
  });
  document.addEventListener(
    "click",
    (e) => {
      const a = e.target.closest?.("a[href]");
      if (!a) return;
      let u;
      try {
        u = new URL(a.getAttribute("href"), document.baseURI);
      } catch {
        return;
      }
      if (!/^https?:$/.test(u.protocol)) return;
      if (guide && u.origin === "https://thoughtmap.jinn-project.com") {
        send(u.hash === "#research" ? "guide_map_research" : "guide_map_collection");
        return;
      }
      const destination=u.hostname==="www.jinn-project.com"?(/^\/archive(?:\/|$)/.test(u.pathname)?"archive":"official"):
        u.hostname==="portfolio.jinn-project.com"?(/^\/music(?:\/|$)/.test(u.pathname)?"music":"portfolio"):
        u.hostname==="rights.jinn-project.com"?"rights":u.hostname==="store.jinn-project.com"?"store":"";
      if (archive) {
        const targetArticle = /^\/archive\/(?:en\/)?(?:articles|summaries)\/((?:n[0-9a-f]+|j[0-9a-f]{32}))(?:\/|$)/.exec(u.pathname);
        if (u.origin === location.origin && a.closest("svg.ka-atlas")) {
          send("ka_atlas_use");
          return;
        }
        if (u.origin === location.origin && targetArticle && u.pathname !== location.pathname) {
          send("ka_article_link", "knowledge-" + targetArticle[1],0,uid(),{destination});
          return;
        }
        if (u.origin === "https://rights.jinn-project.com" || u.origin === "https://portfolio.jinn-project.com") {
          send(u.hostname.startsWith("rights.") ? "ka_rights" : /^\/music(?:\/|$)/.test(u.pathname) ? "ka_music" : "ka_portfolio","",0,uid(),{destination});
          return;
        }
      }
      const id =
        a.closest("[data-jinn-content]")?.dataset.jinnContent || current();
      const kind =
        a.hasAttribute("download") || /\.(pdf|zip|epub)$/i.test(u.pathname)
          ? "download"
          : u.hostname === "doi.org"
            ? "doi"
            : /(^|\.)zenodo\.org$/.test(u.hostname)
              ? "research_external"
              : hosts.includes(u.hostname) && u.hostname !== host
                ? "site_transfer"
                : u.hostname === host
                  ? "internal_click"
                  : "external_click";
      send(kind,id,0,uid(),destination && ["internal_click","site_transfer"].includes(kind)?{destination}:{});
    },
    { capture: true },
  );
  const media = new WeakMap();
  function flush(m) {
    const st = media.get(m);
    if (!st?.on) return;
    const n = performance.now(),
      s = Math.floor((n - st.at) / 1000);
    if (s > 0) {
      send(st.type + "_time", st.id, Math.min(s, 60));
      st.at = n;
    }
  }
  document.addEventListener(
    "playing",
    (e) => {
      const m = e.target;
      if (!m.matches?.("audio,video")) return;
      const id = m.dataset.jinnContent || current();
      if (!id) return;
      let st = media.get(m);
      if (!st || st.id !== id || st.done) {
        st = { id, type: m.tagName === "AUDIO" ? "music" : "video" };
        media.set(m, st);
        send(st.type + "_start", id);
      }
      st.on = true;
      st.at = performance.now();
    },
    true,
  );
  for (const type of ["pause", "waiting", "seeking", "ended"]) {
    document.addEventListener(
      type,
      (e) => {
        const m = e.target,
          st = media.get(m);
        if (!st) return;
        flush(m);
        st.on = false;
        if (type === "ended" && !st.done) {
          send(st.type + "_complete", st.id);
          st.done = true;
        }
      },
      true,
    );
  }
  setInterval(
    () => document.querySelectorAll("audio,video").forEach(flush),
    15000,
  );
  let observed = new WeakSet();
  const observer = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting || observed.has(e.target)) continue;
      observed.add(e.target);
      const d = e.target.dataset;
      send(d.jinnView, d.jinnContent || "");
      observer.unobserve(e.target);
    }
  });
  function watch() {
    for (const n of document.querySelectorAll("[data-jinn-view]"))
      if (!observed.has(n)) observer.observe(n);
  }
  watch();
  new MutationObserver(watch).observe(document.body, {
    childList: true,
    subtree: true,
  });
  addEventListener("jinn-content-view", (e) => {
    const d = e.detail;
    if (
      d &&
      ["select", "exhibition", "lyrics", "research", "page_view"].includes(
        d.kind,
      )
    )
      send(d.kind, d.id || "");
  });
})();
