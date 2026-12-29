/* Cortex PWA Client — Bearer Token Auth (localStorage), Render Cold-Start UX, iOS Web Push, Briefing */

(() => {
  const $ = (id) => document.getElementById(id);

  const TOKEN_STORAGE_KEY = "cortex_api_token";
  const API_BASE_STORAGE_KEY = "cortex_api_base";

  const coldStartBanner = $("cold-start-banner");
  const loginScreen = $("login-screen");
  const appShell = $("app-shell");
  const loginForm = $("login-form");
  const pinInput = $("pin-input");
  const apiBaseInput = $("api-base-input");
  const loginBtn = $("login-btn");
  const loginError = $("login-error");
  const logoutBtn = $("logout-btn");

  const todaySubtitle = $("today-subtitle");
  const pushBadge = $("push-badge");
  const pushStatusText = $("push-status-text");
  const iosInstallGuide = $("ios-install-guide");
  const enablePushBtn = $("enable-push-btn");
  const testPushBtn = $("test-push-btn");
  const disablePushBtn = $("disable-push-btn");
  const pushFeedback = $("push-feedback");

  const briefingTitle = $("briefing-title");
  const briefingMeta = $("briefing-meta");
  const briefingBody = $("briefing-body");
  const refreshBriefingBtn = $("refresh-briefing-btn");
  const connectorsGrid = $("connectors-grid");
  const devicesCountPill = $("devices-count-pill");

  let swRegistration = null;
  let currentSubscription = null;
  let activeSlowRequests = 0;

  // --- Token & API Base Helpers ---

  function getSavedToken() {
    try {
      return localStorage.getItem(TOKEN_STORAGE_KEY) || "";
    } catch (_err) {
      return "";
    }
  }

  function saveToken(token) {
    try {
      if (token) {
        localStorage.setItem(TOKEN_STORAGE_KEY, token);
      } else {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch (_err) {}
  }

  function getApiBaseUrl() {
    let saved = "";
    try {
      saved = (localStorage.getItem(API_BASE_STORAGE_KEY) || "").trim();
    } catch (_err) {}
    const fromConfig =
      (window.CORTEX_CONFIG && typeof window.CORTEX_CONFIG.apiBaseUrl === "string"
        ? window.CORTEX_CONFIG.apiBaseUrl
        : ""
      ).trim();
    return (saved || fromConfig).replace(/\/+$/, "");
  }

  function saveApiBaseUrl(url) {
    const cleaned = (url || "").trim().replace(/\/+$/, "");
    try {
      if (cleaned) {
        localStorage.setItem(API_BASE_STORAGE_KEY, cleaned);
      } else {
        localStorage.removeItem(API_BASE_STORAGE_KEY);
      }
    } catch (_err) {}
  }

  // --- Platform & Push Helpers ---

  function isIOS() {
    const ua = navigator.userAgent || "";
    const isAppleMobile = /iPhone|iPad|iPod/i.test(ua);
    const isIPadOS = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
    return isAppleMobile || isIPadOS;
  }

  function isStandaloneMode() {
    return (
      window.navigator.standalone === true ||
      window.matchMedia("(display-mode: standalone)").matches
    );
  }

  function urlBase64ToUint8Array(base64String) {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
    const rawData = window.atob(base64);
    const outputArray = new Uint8Array(rawData.length);
    for (let i = 0; i < rawData.length; ++i) {
      outputArray[i] = rawData.charCodeAt(i);
    }
    return outputArray;
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function renderSimpleMarkdown(md) {
    const lines = String(md || "").split(/\r?\n/);
    const out = [];
    let inList = false;

    const formatInline = (text) =>
      escapeHtml(text)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`(.+?)`/g, "<code>$1</code>");

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line) {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        continue;
      }
      if (line.startsWith("### ")) {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        out.push(`<h3>${formatInline(line.slice(4))}</h3>`);
      } else if (line.startsWith("- ")) {
        if (!inList) {
          out.push("<ul>");
          inList = true;
        }
        out.push(`<li>${formatInline(line.slice(2))}</li>`);
      } else {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        out.push(`<p>${formatInline(line)}</p>`);
      }
    }
    if (inList) out.push("</ul>");
    return out.join("\n");
  }

  function showFeedback(el, message, isError = false) {
    el.textContent = message;
    el.className = isError ? "error-text" : "feedback-text";
    el.classList.remove("hidden");
  }

  async function apiFetch(path, options = {}) {
    const base = getApiBaseUrl();
    const url = `${base}${path}`;
    const token = options.overrideToken !== undefined ? options.overrideToken : getSavedToken();

    const headers = {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }

    // Show friendly Render Free cold-start indicator if request takes >2.5s
    let markedSlow = false;
    const slowTimer = setTimeout(() => {
      markedSlow = true;
      activeSlowRequests += 1;
      if (coldStartBanner) coldStartBanner.classList.remove("hidden");
    }, 2500);

    try {
      const resp = await fetch(url, {
        credentials: base ? "omit" : "same-origin",
        ...options,
        headers,
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        if (resp.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/me") {
          saveToken("");
          showLogin("Lejárt vagy érvénytelen API token. Jelentkezz be újra.");
        }
        throw new Error(data.detail || `HTTP ${resp.status}`);
      }
      return data;
    } finally {
      clearTimeout(slowTimer);
      if (markedSlow) {
        activeSlowRequests = Math.max(0, activeSlowRequests - 1);
        if (activeSlowRequests === 0 && coldStartBanner) {
          coldStartBanner.classList.add("hidden");
        }
      }
    }
  }

  // --- View Switching ---

  function showLogin(msg = "") {
    appShell.classList.add("hidden");
    loginScreen.classList.remove("hidden");
    if (apiBaseInput) {
      apiBaseInput.value = getApiBaseUrl();
    }
    if (msg) {
      showFeedback(loginError, msg, true);
    } else {
      loginError.classList.add("hidden");
    }
    setTimeout(() => pinInput.focus(), 50);
  }

  function showApp() {
    loginScreen.classList.add("hidden");
    appShell.classList.remove("hidden");
    const fmt = new Intl.DateTimeFormat("hu-HU", {
      weekday: "long",
      month: "long",
      day: "numeric",
    });
    todaySubtitle.textContent = fmt.format(new Date());
  }

  // --- Service Worker & Web Push ---

  async function initPushState() {
    const ios = isIOS();
    const standalone = isStandaloneMode();

    if (ios && !standalone) {
      iosInstallGuide.classList.remove("hidden");
      pushBadge.textContent = "Főképernyő kell";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent =
        "iPhone-on a Safari csak Főképernyőre mentett PWA-ban engedi a push értesítéseket.";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      return;
    }

    iosInstallGuide.classList.add("hidden");

    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      pushBadge.textContent = "Nem támogatott";
      pushBadge.className = "pill pill-muted";
      pushStatusText.textContent = "Ez a böngésző nem támogatja a Web Push API-t (HTTPS vagy localhost kell).";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      return;
    }

    try {
      swRegistration = await navigator.serviceWorker.register("/sw.js", { scope: "/" });
      await navigator.serviceWorker.ready;
      currentSubscription = await swRegistration.pushManager.getSubscription();
      updatePushUI();
    } catch (err) {
      pushBadge.textContent = "SW hiba";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent = `Service Worker hiba: ${err.message}`;
    }
  }

  function updatePushUI() {
    const perm = typeof Notification !== "undefined" ? Notification.permission : "default";
    if (currentSubscription && perm === "granted") {
      pushBadge.textContent = "Aktív";
      pushBadge.className = "pill pill-ok";
      pushStatusText.textContent = "Ez az eszköz fogadja a 08:30-as reggeli briefing értesítéseket.";
      enablePushBtn.textContent = "Újraszinkronizálás";
      enablePushBtn.disabled = false;
      testPushBtn.disabled = false;
      disablePushBtn.classList.remove("hidden");
    } else if (perm === "denied") {
      pushBadge.textContent = "Tiltva";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent = "Az értesítések tiltva vannak a rendszerbeállításokban.";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      disablePushBtn.classList.add("hidden");
    } else {
      pushBadge.textContent = "Kikapcsolva";
      pushBadge.className = "pill pill-muted";
      pushStatusText.textContent = "Kapcsold be a natív iPhone értesítéseket egy koppintással.";
      enablePushBtn.textContent = "Értesítések bekapcsolása";
      enablePushBtn.disabled = false;
      testPushBtn.disabled = true;
      disablePushBtn.classList.add("hidden");
    }
  }

  async function enablePush() {
    pushFeedback.classList.add("hidden");
    enablePushBtn.disabled = true;

    try {
      if (!swRegistration) {
        swRegistration = await navigator.serviceWorker.register("/sw.js", { scope: "/" });
        await navigator.serviceWorker.ready;
      }

      // iOS requires Notification.requestPermission() directly inside user tap handler
      const permission = await Notification.requestPermission();
      if (permission !== "granted") {
        showFeedback(pushFeedback, "Az értesítési engedély nem lett megadva.", true);
        updatePushUI();
        return;
      }

      const vapidInfo = await apiFetch("/api/push/vapid-public-key");
      if (!vapidInfo.configured || !vapidInfo.public_key) {
        throw new Error("A szerveren nincs beállítva a VAPID_PUBLIC_KEY.");
      }

      let sub = await swRegistration.pushManager.getSubscription();
      if (!sub) {
        sub = await swRegistration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(vapidInfo.public_key),
        });
      }

      const subJson = sub.toJSON();
      const res = await apiFetch("/api/push/subscribe", {
        method: "POST",
        body: JSON.stringify({
          endpoint: subJson.endpoint,
          keys: subJson.keys,
        }),
      });

      currentSubscription = sub;
      updatePushUI();
      devicesCountPill.textContent = `${res.devices_count} eszköz`;
      showFeedback(pushFeedback, "Push értesítések aktívak! Nyomd meg a Teszt Push gombot.");
    } catch (err) {
      showFeedback(pushFeedback, `Hiba: ${err.message}`, true);
      updatePushUI();
    }
  }

  async function disablePush() {
    pushFeedback.classList.add("hidden");
    try {
      if (currentSubscription) {
        const ep = currentSubscription.endpoint;
        await currentSubscription.unsubscribe();
        await apiFetch("/api/push/unsubscribe", {
          method: "POST",
          body: JSON.stringify({ endpoint: ep }),
        });
        currentSubscription = null;
      }
      updatePushUI();
      await loadStatus();
      showFeedback(pushFeedback, "Értesítések kikapcsolva ezen az eszközön.");
    } catch (err) {
      showFeedback(pushFeedback, `Kikapcsolási hiba: ${err.message}`, true);
    }
  }

  async function sendTestPush() {
    pushFeedback.classList.add("hidden");
    testPushBtn.disabled = true;
    try {
      const res = await apiFetch("/api/push/test", {
        method: "POST",
        body: JSON.stringify({}),
      });
      if (res.sent > 0) {
        showFeedback(pushFeedback, `Teszt értesítés elküldve (${res.sent} eszközre)!`);
      } else {
        const errMsg = (res.errors && res.errors[0]) || "Nem sikerült kiküldeni.";
        showFeedback(pushFeedback, errMsg, true);
      }
    } catch (err) {
      showFeedback(pushFeedback, `Teszt push hiba: ${err.message}`, true);
    } finally {
      testPushBtn.disabled = !currentSubscription;
    }
  }

  // --- Briefing & Status ---

  function renderBriefing(briefing) {
    if (!briefing) {
      briefingTitle.textContent = "Reggeli Briefing";
      briefingMeta.textContent = "Még nincs mentett briefing";
      briefingBody.innerHTML =
        '<p class="muted">Koppints a <strong>Frissítés</strong> gombra az első reggeli briefing elkészítéséhez.</p>';
      return;
    }
    briefingTitle.textContent = briefing.title || "Reggeli Briefing";
    const dt = briefing.generated_at ? new Date(briefing.generated_at) : null;
    const dtStr = dt
      ? dt.toLocaleString("hu-HU", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })
      : "";
    const modelLabel =
      briefing.model_used === "deterministic-fallback" ? "Alap összefoglaló" : briefing.model_used;
    briefingMeta.textContent = `${dtStr} • ${modelLabel}`;
    briefingBody.innerHTML = renderSimpleMarkdown(briefing.summary_markdown);
  }

  async function loadBriefing() {
    try {
      const data = await apiFetch("/api/briefing");
      renderBriefing(data.briefing);
    } catch (err) {
      briefingMeta.textContent = `Betöltési hiba: ${err.message}`;
    }
  }

  async function refreshBriefing() {
    refreshBriefingBtn.disabled = true;
    refreshBriefingBtn.textContent = "Frissítés…";
    try {
      const data = await apiFetch("/api/briefing/refresh", { method: "POST" });
      renderBriefing(data.briefing);
    } catch (err) {
      briefingMeta.textContent = `Hiba: ${err.message}`;
    } finally {
      refreshBriefingBtn.disabled = false;
      refreshBriefingBtn.textContent = "Frissítés";
    }
  }

  async function loadStatus() {
    try {
      const st = await apiFetch("/api/status");
      const dbLabel = st.storage_backend === "postgres" ? "Postgres" : "SQLite";
      devicesCountPill.textContent = `${st.push_devices} eszköz • ${dbLabel}`;
      const labels = [
        ["iCloud Naptár", st.connectors.icloud_calendar],
        ["UM Canvas", st.connectors.canvas_um],
        ["UM GitLab", st.connectors.gitlab_um],
        ["Yahoo Mail", st.connectors.yahoo_mail],
        ["Gmail UM", st.connectors.gmail_maastricht],
        ["Enable Banking", st.connectors.banking_eb],
        ["Gemini AI", st.gemini_configured],
        ["VAPID Push", st.vapid_configured],
      ];
      connectorsGrid.innerHTML = labels
        .map(
          ([name, ok]) =>
            `<div class="connector-tile">
              <span>${escapeHtml(name)}</span>
              <span class="dot ${ok ? "dot-on" : "dot-off"}" title="${ok ? "Beállítva" : "Nincs beállítva"}"></span>
            </div>`
        )
        .join("");
    } catch (_err) {
      // Handled by apiFetch
    }
  }

  // --- Tabs ---

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".tab-panel").forEach((panel) => {
        panel.classList.toggle("hidden", panel.id !== `tab-${target}`);
      });
    });
  });

  // --- Event Listeners ---

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    loginError.classList.add("hidden");
    loginBtn.disabled = true;

    const candidate = pinInput.value.trim();
    if (apiBaseInput) {
      saveApiBaseUrl(apiBaseInput.value);
    }

    try {
      await apiFetch("/api/auth/login", {
        method: "POST",
        overrideToken: candidate,
        body: JSON.stringify({ token: candidate }),
      });
      saveToken(candidate);
      pinInput.value = "";
      await bootstrapAuthenticated();
    } catch (err) {
      showFeedback(loginError, err.message, true);
    } finally {
      loginBtn.disabled = false;
    }
  });

  logoutBtn.addEventListener("click", async () => {
    await apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    saveToken("");
    showLogin();
  });

  enablePushBtn.addEventListener("click", enablePush);
  disablePushBtn.addEventListener("click", disablePush);
  testPushBtn.addEventListener("click", sendTestPush);
  refreshBriefingBtn.addEventListener("click", refreshBriefing);

  // --- Bootstrap ---

  async function bootstrapAuthenticated() {
    showApp();
    await Promise.all([loadStatus(), loadBriefing(), initPushState()]);
  }

  async function init() {
    try {
      const me = await apiFetch("/api/auth/me");
      if (me.authenticated) {
        await bootstrapAuthenticated();
      } else {
        showLogin(
          me.auth_configured
            ? ""
            : "A szerveren még nincs beállítva az API_TOKEN (vagy APP_ACCESS_PIN)."
        );
      }
    } catch (err) {
      showLogin(`Kapcsolódási hiba: ${err.message}`);
    }
  }

  init();
})();
