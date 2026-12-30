/* Cortex PWA Client — Bearer Token Auth (localStorage), Render Cold-Start UX, iOS Web Push, Briefing */

(() => {
  const $ = (id) => document.getElementById(id);

  const TOKEN_STORAGE_KEY = "cortex_api_token";
  const API_BASE_STORAGE_KEY = "cortex_api_base";

  const coldStartBanner = $("cold-start-banner");
  const coldStartText = $("cold-start-text");
  const coldStartDismiss = $("cold-start-dismiss");
  const loginScreen = $("login-screen");
  const appShell = $("app-shell");
  const loginForm = $("login-form");
  const pinInput = $("pin-input");
  const apiBaseInput = $("api-base-input");
  const loginBtn = $("login-btn");
  const demoLoginWrap = $("demo-login-wrap");
  const demoLoginBtn = $("demo-login-btn");
  const demoModeBanner = $("demo-mode-banner");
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
  const revolutQuickChip = $("revolut-quick-chip");
  const revolutFinPill = $("revolut-fin-pill");
  const devicesCountPill = $("devices-count-pill");
  const telemetryLamps = $("telemetry-lamps");
  const telemetryStorage = $("telemetry-storage");

  // Phase 2 Dashboard elements
  const refreshDashboardBtn = $("refresh-dashboard-btn");
  const toggleEventFormBtn = $("toggle-event-form-btn");
  const newEventForm = $("new-event-form");
  const evSummary = $("ev-summary");
  const evStart = $("ev-start");
  const evEnd = $("ev-end");
  const evCalendar = $("ev-calendar");
  const evLocation = $("ev-location");
  const evDescription = $("ev-description");
  const evConfirmBox = $("ev-confirm-box");
  const evConfirmSummary = $("ev-confirm-summary");
  const evConfirmSubmitBtn = $("ev-confirm-submit-btn");
  const evConfirmCancelBtn = $("ev-confirm-cancel-btn");
  const evFeedback = $("ev-feedback");
  const dashCalMeta = $("dash-cal-meta");
  const dashCalPills = $("dash-cal-pills");
  const dashCalList = $("dash-cal-list");
  const dashUniMeta = $("dash-uni-meta");
  const dashUniBadge = $("dash-uni-badge");
  const dashUniContent = $("dash-uni-content");
  const dashFinMeta = $("dash-fin-meta");
  const dashBankAccounts = $("dash-bank-accounts");
  const dashBankSpending = $("dash-bank-spending");
  const dashBankTxs = $("dash-bank-txs");
  const paymentQrForm = $("payment-qr-form");
  const qrAmount = $("qr-amount");
  const qrCurrency = $("qr-currency");
  const qrMode = $("qr-mode");
  const qrNote = $("qr-note");
  const qrFeedback = $("qr-feedback");
  const qrResult = $("qr-result");
  const qrImage = $("qr-image");
  const qrLink = $("qr-link");
  const qrCopyBtn = $("qr-copy-btn");

  // Phase 3 Chat & Monitor elements
  const chatMessagesEl = $("chat-messages");
  const chatPendingEl = $("chat-pending-actions");
  const chatForm = $("chat-form");
  const chatInput = $("chat-input");
  const chatSendBtn = $("chat-send-btn");
  const chatClearBtn = $("chat-clear-btn");
  const chatFeedback = $("chat-feedback");
  const monitorMeta = $("monitor-meta");
  const monitorBody = $("monitor-status-body");
  const monitorRunBtn = $("monitor-run-btn");
  const monitorFeedback = $("monitor-feedback");

  let swRegistration = null;
  let currentSubscription = null;
  let activeSlowRequests = 0;
  let dashboardLoaded = false;
  let chatLoaded = false;
  let dashboardData = null;
  let selectedCalendarFilter = "";
  let pendingEventPayload = null;
  let lastQrUrl = "";
  let isDemoMode = false;
  let demoChatMessages = [];
  let demoPendingActions = [];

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

  function safeHttpUrl(url) {
    const raw = String(url || "").trim();
    if (/^https?:\/\/\S+$/i.test(raw)) return raw;
    return "";
  }

  function safeHexColor(color, fallback = "#4c8df6") {
    const raw = String(color || "").trim();
    return /^#[0-9a-fA-F]{3,8}$/.test(raw) ? raw : fallback;
  }

  function extractUrl(text) {
    const m = String(text || "").match(/https?:\/\/[^\s<>)"']+/i);
    return m ? m[0] : "";
  }

  function renderSimpleMarkdown(md) {
    const lines = String(md || "").split(/\r?\n/);
    const out = [];
    let inList = false;

    const formatInline = (text) => {
      const tokens = [];
      const stash = (html) => {
        const key = `\u0000L${tokens.length}\u0000`;
        tokens.push(html);
        return key;
      };
      // Markdown links [label](https://...)
      let work = String(text || "").replace(
        /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
        (_m, label, href) =>
          stash(
            `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)} ↗</a>`
          )
      );
      work = escapeHtml(work)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`(https?:\/\/[^`]+)`/g, (_m, href) =>
          stash(`<a href="${href}" target="_blank" rel="noopener noreferrer">${href} ↗</a>`)
        )
        .replace(/`(.+?)`/g, "<code>$1</code>")
        .replace(/(https?:\/\/[^\s<]+)/g, (href) => {
          const clean = href.replace(/[.,;:!?)]+$/, "");
          const trail = href.slice(clean.length);
          return `<a href="${clean}" target="_blank" rel="noopener noreferrer">${clean} ↗</a>${trail}`;
        });
      return work.replace(/\u0000L(\d+)\u0000/g, (_m, idx) => tokens[Number(idx)] || "");
    };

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

    // Non-overlapping sync strip after 3.5s, waking note after 10s, and hard 35s abort timeout
    let markedSlow = false;
    const slowTimer = setTimeout(() => {
      markedSlow = true;
      activeSlowRequests += 1;
      if (coldStartText) coldStartText.textContent = "Syncing live data…";
      if (coldStartBanner) coldStartBanner.classList.remove("hidden");
    }, 3500);

    const wakeTimer = setTimeout(() => {
      if (coldStartText) coldStartText.textContent = "Waking cloud server (~30s)…";
    }, 10000);

    const controller = new AbortController();
    const timeoutMs = typeof options.timeoutMs === "number" ? options.timeoutMs : 65000;
    const abortTimer = setTimeout(() => controller.abort(), timeoutMs);

    try {
      const resp = await fetch(url, {
        credentials: base ? "omit" : "same-origin",
        ...options,
        headers,
        signal: controller.signal,
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        if (resp.status === 401 && path !== "/api/auth/login" && path !== "/api/auth/me") {
          saveToken("");
          showLogin("Expired or invalid API token. Please sign in again.");
        }
        throw new Error(data.detail || `HTTP ${resp.status}`);
      }
      return data;
    } catch (err) {
      if (err && err.name === "AbortError") {
        throw new Error("Request timed out — tap Refresh to retry.");
      }
      throw err;
    } finally {
      clearTimeout(slowTimer);
      clearTimeout(wakeTimer);
      clearTimeout(abortTimer);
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
    if (window.matchMedia && window.matchMedia("(pointer: fine)").matches) {
      setTimeout(() => pinInput.focus(), 50);
    }
  }

  function showApp() {
    loginScreen.classList.add("hidden");
    appShell.classList.remove("hidden");
    const fmt = new Intl.DateTimeFormat("en-US", {
      weekday: "long",
      month: "long",
      day: "numeric",
    });
    todaySubtitle.textContent = fmt.format(new Date());
  }

  // --- Service Worker & Web Push ---

  async function initPushState() {
    if (isDemoMode) {
      iosInstallGuide.classList.add("hidden");
      pushBadge.textContent = "Demo Mode";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent =
        "Web Push registration is disabled in Read-Only Demo Mode. Sign in as owner to manage iPhone push devices.";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      disablePushBtn.classList.add("hidden");
      return;
    }

    const ios = isIOS();
    const standalone = isStandaloneMode();

    if (ios && !standalone) {
      iosInstallGuide.classList.remove("hidden");
      pushBadge.textContent = "Home Screen Needed";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent =
        "On iPhone, Safari only allows Web Push notifications from an app added to the Home Screen.";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      return;
    }

    iosInstallGuide.classList.add("hidden");

    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      pushBadge.textContent = "Unsupported";
      pushBadge.className = "pill pill-muted";
      pushStatusText.textContent = "This browser does not support the Web Push API (requires HTTPS or localhost).";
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
      pushBadge.textContent = "SW Error";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent = `Service Worker error: ${err.message}`;
    }
  }

  function updatePushUI() {
    const perm = typeof Notification !== "undefined" ? Notification.permission : "default";
    if (currentSubscription && perm === "granted") {
      pushBadge.textContent = "Active";
      pushBadge.className = "pill pill-ok";
      pushStatusText.textContent = "This device receives daily 08:30 morning briefing notifications.";
      enablePushBtn.textContent = "Resync Device";
      enablePushBtn.disabled = false;
      testPushBtn.disabled = false;
      disablePushBtn.classList.remove("hidden");
    } else if (perm === "denied") {
      pushBadge.textContent = "Blocked";
      pushBadge.className = "pill pill-warn";
      pushStatusText.textContent = "Notifications are blocked in your browser or system settings.";
      enablePushBtn.disabled = true;
      testPushBtn.disabled = true;
      disablePushBtn.classList.add("hidden");
    } else {
      pushBadge.textContent = "Off";
      pushBadge.className = "pill pill-muted";
      pushStatusText.textContent = "Enable native iPhone or browser push notifications with one tap.";
      enablePushBtn.textContent = "Enable Notifications";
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
        showFeedback(pushFeedback, "Notification permission was not granted.", true);
        updatePushUI();
        return;
      }

      const vapidInfo = await apiFetch("/api/push/vapid-public-key");
      if (!vapidInfo.configured || !vapidInfo.public_key) {
        throw new Error("VAPID_PUBLIC_KEY is not configured on the server.");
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
      const deviceWord = res.devices_count === 1 ? "device" : "devices";
      devicesCountPill.textContent = `${res.devices_count} ${deviceWord}`;
      showFeedback(pushFeedback, "Push notifications enabled! Tap Test Push to verify.");
    } catch (err) {
      showFeedback(pushFeedback, `Error: ${err.message}`, true);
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
      showFeedback(pushFeedback, "Notifications disabled on this device.");
    } catch (err) {
      showFeedback(pushFeedback, `Disable failed: ${err.message}`, true);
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
        const deviceWord = res.sent === 1 ? "device" : "devices";
        showFeedback(pushFeedback, `Test notification sent to ${res.sent} ${deviceWord}!`);
      } else {
        const errMsg = (res.errors && res.errors[0]) || "Failed to send test notification.";
        showFeedback(pushFeedback, errMsg, true);
      }
    } catch (err) {
      showFeedback(pushFeedback, `Test push error: ${err.message}`, true);
    } finally {
      testPushBtn.disabled = !currentSubscription;
    }
  }

  // --- Briefing & Status ---

  function renderBriefing(briefing) {
    if (!briefing) {
      briefingTitle.textContent = "Morning Briefing";
      briefingMeta.textContent = "No saved briefing yet";
      briefingBody.innerHTML =
        '<p class="muted">Tap <strong>Refresh</strong> to generate your first morning briefing.</p>';
      return;
    }
    briefingTitle.textContent = briefing.title || "Morning Briefing";
    const dt = briefing.generated_at ? new Date(briefing.generated_at) : null;
    const dtStr = dt
      ? dt.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })
      : "";
    const modelLabel =
      briefing.model_used === "deterministic-fallback" ? "Structured summary" : briefing.model_used;
    briefingMeta.textContent = `${dtStr} • ${modelLabel}`;
    briefingBody.innerHTML = renderSimpleMarkdown(briefing.summary_markdown);
  }

  async function loadBriefing() {
    try {
      const data = await apiFetch("/api/briefing");
      renderBriefing(data.briefing);
    } catch (err) {
      briefingMeta.textContent = `Load error: ${err.message}`;
    }
  }

  async function refreshBriefing() {
    refreshBriefingBtn.disabled = true;
    refreshBriefingBtn.textContent = "Refreshing…";
    try {
      const data = await apiFetch("/api/briefing/refresh", { method: "POST" });
      renderBriefing(data.briefing);
    } catch (err) {
      briefingMeta.textContent = `Error: ${err.message}`;
    } finally {
      refreshBriefingBtn.disabled = false;
      refreshBriefingBtn.textContent = "Refresh";
    }
  }

  async function loadStatus() {
    try {
      const st = await apiFetch("/api/status");
      const dbLabel =
        st.storage_backend === "demo"
          ? "DEMO"
          : st.storage_backend === "postgres"
            ? "PG"
            : "SQLITE";
      const deviceWord = st.push_devices === 1 ? "device" : "devices";
      devicesCountPill.textContent = `${st.push_devices} ${deviceWord} • ${dbLabel}`;

      if (telemetryStorage) {
        telemetryStorage.textContent = `${dbLabel} • ${st.push_devices} PUSH`;
      }
      if (telemetryLamps) {
        const lamps = [
          ["CAL", st.connectors.icloud_calendar, "on"],
          ["UNI", st.connectors.canvas_um, "on"],
          ["GIT", st.connectors.gitlab_um, "on"],
          ["MAIL", st.connectors.yahoo_mail || st.connectors.gmail_maastricht, "on"],
          ["BANK", st.connectors.banking_eb, "on"],
          ["AI", st.gemini_configured, "accent"],
        ];
        telemetryLamps.innerHTML = lamps
          .map(
            ([code, ok, cls]) =>
              `<span class="lamp-item" title="${escapeHtml(code)}: ${ok ? "online" : "offline"}"><span class="lamp-dot ${ok ? cls : ""}"></span>${escapeHtml(code)}</span>`
          )
          .join("");
      }

      const revTag = String(st.revolut_tag || "").trim().replace(/^@/, "");
      const revUrl = revTag ? `https://revolut.me/${encodeURIComponent(revTag)}` : "";
      if (revolutQuickChip) {
        if (revUrl) {
          revolutQuickChip.href = revUrl;
          revolutQuickChip.textContent = `revolut.me/${revTag} ↗`;
          revolutQuickChip.classList.remove("hidden");
        } else {
          revolutQuickChip.classList.add("hidden");
        }
      }
      if (revolutFinPill && revUrl) {
        revolutFinPill.href = revUrl;
      }

      const labels = [
        ["iCloud Calendar", st.connectors.icloud_calendar, "https://www.icloud.com/calendar/"],
        ["UM Canvas", st.connectors.canvas_um, "https://canvas.maastrichtuniversity.nl/"],
        ["UM GitLab", st.connectors.gitlab_um, "https://gitlab.maastrichtuniversity.nl/"],
        ["Yahoo Mail", st.connectors.yahoo_mail, "https://mail.yahoo.com/"],
        ["Gmail UM", st.connectors.gmail_maastricht, "https://mail.google.com/mail/u/0/#label/Maastricht"],
        ["Enable Banking", st.connectors.banking_eb, revUrl],
        ["Gemini AI", st.gemini_configured, ""],
        ["VAPID Push", st.vapid_configured, ""],
      ];
      connectorsGrid.innerHTML = labels
        .map(([name, ok, href]) => {
          const inner = `<span>${escapeHtml(name)}${href ? ' <span class="link-arrow" aria-hidden="true">↗</span>' : ""}</span>
              <span class="dot ${ok ? "dot-on" : "dot-off"}" title="${ok ? "Configured" : "Not configured"}"></span>`;
          if (href) {
            return `<a class="connector-tile connector-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${inner}</a>`;
          }
          return `<div class="connector-tile">${inner}</div>`;
        })
        .join("");
    } catch (_err) {
      // Handled by apiFetch
    }
  }

  // --- Phase 2: Interactive Dashboard ---

  function setDefaultEventTimes() {
    if (!evStart || !evEnd || evStart.value) return;
    const start = new Date();
    start.setMinutes(0, 0, 0);
    start.setHours(start.getHours() + 1);
    const end = new Date(start.getTime() + 60 * 60 * 1000);
    const toLocalInput = (d) =>
      new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    evStart.value = toLocalInput(start);
    evEnd.value = toLocalInput(end);
  }

  function renderDashboardCalendar(cal) {
    if (!cal) return;
    if (cal.status === "unconfigured") {
      dashCalMeta.textContent = "iCloud Calendar is not configured";
      dashCalPills.innerHTML = "";
      dashCalList.innerHTML = '<p class="muted small">Configure ICLOUD_EMAIL &amp; ICLOUD_APP_PASSWORD in .env.</p>';
      return;
    }
    if (cal.status === "error") {
      dashCalMeta.textContent = `Calendar error: ${cal.error || "failed"}`;
      return;
    }

    const cals = cal.calendars || [];
    const events = cal.upcoming_events || [];
    const todayCount = (cal.today_events || []).length;
    dashCalMeta.textContent = `${todayCount} today • ${events.length} upcoming (7 days)`;

    if (evCalendar) {
      const prev = evCalendar.value;
      evCalendar.innerHTML =
        '<option value="">Default iCloud Calendar</option>' +
        cals.map((c) => `<option value="${escapeHtml(c.name)}">${escapeHtml(c.name)}</option>`).join("");
      evCalendar.value = prev;
    }

    const pills = [
      `<button type="button" class="cal-pill ${selectedCalendarFilter === "" ? "active" : ""}" data-cal="">All</button>`,
      ...cals.map(
        (c) =>
          `<button type="button" class="cal-pill ${selectedCalendarFilter === c.name ? "active" : ""}" data-cal="${escapeHtml(c.name)}">
            <span class="cal-dot" style="background:${escapeHtml(c.color)}"></span>${escapeHtml(c.name)}
          </button>`
      ),
    ];
    dashCalPills.innerHTML = pills.join("");
    dashCalPills.querySelectorAll(".cal-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedCalendarFilter = btn.dataset.cal || "";
        renderDashboardCalendar(cal);
      });
    });

    const filtered = selectedCalendarFilter
      ? events.filter((e) => e.calendar === selectedCalendarFilter)
      : events;

    if (!filtered.length) {
      dashCalList.innerHTML = '<p class="muted small">No upcoming events for this filter.</p>';
      return;
    }

    dashCalList.innerHTML = filtered
      .slice(0, 15)
      .map((ev) => {
        const startText = ev.all_day ? `${(ev.start || "").slice(0, 10)} (All day)` : (ev.start || "").slice(0, 16).replace("T", " ");
        const loc = ev.location ? ` • ${escapeHtml(ev.location)}` : "";
        const evUrl = extractUrl(ev.location) || extractUrl(ev.description) || "https://www.icloud.com/calendar/";
        const accent = safeHexColor(ev.color, "#4c8df6");
        return `<a class="dash-item dash-link" href="${escapeHtml(evUrl)}" target="_blank" rel="noopener noreferrer">
          <div class="dash-row">
            <div class="dash-item-title"><span class="cal-dot" style="background:${accent}" aria-hidden="true"></span><span>${escapeHtml(ev.summary)}</span></div>
            <span class="link-arrow" aria-hidden="true">↗</span>
          </div>
          <div class="muted small tabular">${escapeHtml(startText)} • ${escapeHtml(ev.calendar || "")}${loc}</div>
        </a>`;
      })
      .join("");
  }

  function renderDashboardUniversity(uni) {
    if (!uni) return;
    const canvas = uni.canvas || {};
    const gitlab = uni.gitlab || {};
    const mail = uni.mail || {};

    const deadlines = canvas.upcoming || [];
    const announcements = canvas.announcements || [];
    const issues = gitlab.open_issues || [];
    const unreadTotal = mail.total_unread || 0;

    dashUniBadge.textContent = `${deadlines.length} due • ${issues.length} issues`;
    dashUniMeta.textContent = `${unreadTotal} unread mail • ${(gitlab.project && gitlab.project.path) || "GitLab"}`;

    const gitlabProjUrl =
      safeHttpUrl(gitlab.project && gitlab.project.web_url) || "https://gitlab.maastrichtuniversity.nl/";

    const parts = [
      `<div class="quick-links-row">
        <a class="quick-link-chip" href="https://canvas.maastrichtuniversity.nl/" target="_blank" rel="noopener noreferrer">Canvas ↗</a>
        <a class="quick-link-chip" href="${escapeHtml(gitlabProjUrl)}" target="_blank" rel="noopener noreferrer">GitLab ↗</a>
        <a class="quick-link-chip" href="https://studentportal.maastrichtuniversity.nl/" target="_blank" rel="noopener noreferrer">UM Portal ↗</a>
        <a class="quick-link-chip" href="https://mail.google.com/mail/u/0/#label/Maastricht" target="_blank" rel="noopener noreferrer">Gmail UM ↗</a>
      </div>`,
    ];

    parts.push("<h3>Canvas Deadlines</h3>");
    if (canvas.status === "unconfigured") {
      parts.push('<p class="muted small">UM Canvas is not configured.</p>');
    } else if (!deadlines.length) {
      parts.push('<p class="muted small">No upcoming Canvas deadlines in the next 14 days.</p>');
    } else {
      parts.push(
        deadlines
          .slice(0, 6)
          .map((d) => {
            const href = safeHttpUrl(d.url) || "https://canvas.maastrichtuniversity.nl/calendar";
            return `<a class="dash-item dash-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">
              <div class="dash-row">
                <div class="dash-item-title">${escapeHtml(d.title)}</div>
                <span class="link-arrow" aria-hidden="true">↗</span>
              </div>
              <div class="muted small tabular">${escapeHtml(String(d.due_at || "").slice(0, 16).replace("T", " "))}${d.course ? " • " + escapeHtml(d.course) : ""}</div>
            </a>`;
          })
          .join("")
      );
    }

    if (announcements.length) {
      parts.push("<h3>Latest Announcements</h3>");
      parts.push(
        announcements
          .slice(0, 3)
          .map((a) => {
            const href = safeHttpUrl(a.url) || "https://canvas.maastrichtuniversity.nl/";
            return `<a class="dash-item dash-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">
              <div class="dash-row">
                <div class="dash-item-title">${escapeHtml(a.title)}</div>
                <span class="link-arrow" aria-hidden="true">↗</span>
              </div>
              <div class="muted small">${escapeHtml((a.excerpt || "").slice(0, 120))}</div>
            </a>`;
          })
          .join("")
      );
    }

    parts.push("<h3>GitLab Open Issues</h3>");
    if (gitlab.status === "unconfigured") {
      parts.push('<p class="muted small">UM GitLab is not configured.</p>');
    } else if (!issues.length) {
      parts.push('<p class="muted small">No open GitLab issues.</p>');
    } else {
      parts.push(
        issues
          .slice(0, 6)
          .map((i) => {
            const href = safeHttpUrl(i.web_url) || gitlabProjUrl;
            return `<a class="dash-item dash-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">
              <div class="dash-row">
                <div class="dash-item-title"><span class="tabular">#${escapeHtml(i.iid)}</span> ${escapeHtml(i.title)}</div>
                <span class="link-arrow" aria-hidden="true">↗</span>
              </div>
              <div class="muted small">${(i.labels || []).map(escapeHtml).join(", ") || "open"}</div>
            </a>`;
          })
          .join("")
      );
    }

    parts.push(`<h3>Unread Mail (${unreadTotal})</h3>`);
    const mailBuckets = [
      ["Maastricht", mail.maastricht_unread || [], "https://mail.google.com/mail/u/0/#label/Maastricht"],
      ["Gmail", mail.gmail_unread || [], "https://mail.google.com/mail/u/0/#inbox"],
      ["Yahoo", mail.yahoo_unread || [], "https://mail.yahoo.com/"],
    ];
    const mailRows = [];
    for (const [label, list, baseHref] of mailBuckets) {
      for (const m of list.slice(0, 4)) {
        const subject = m.subject || "(no subject)";
        const href =
          label === "Yahoo"
            ? baseHref
            : `https://mail.google.com/mail/u/0/#search/${encodeURIComponent(subject)}`;
        mailRows.push(
          `<a class="dash-item dash-link" href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">
            <div class="dash-row">
              <div class="dash-item-title">[${escapeHtml(label)}] ${escapeHtml(subject)}</div>
              <span class="link-arrow" aria-hidden="true">↗</span>
            </div>
            <div class="muted small">${escapeHtml(m.from || "")}</div>
          </a>`
        );
      }
    }
    if (mail.status === "unconfigured") {
      parts.push('<p class="muted small">Email sync is not configured.</p>');
    } else if (!mailRows.length) {
      parts.push('<p class="muted small">Inbox zero — no unread emails.</p>');
    } else {
      parts.push(mailRows.join(""));
    }

    dashUniContent.innerHTML = parts.join("");
  }

  function renderDashboardFinances(fin) {
    if (!fin) return;
    if (fin.revolut_tag) {
      const tag = String(fin.revolut_tag).trim().replace(/^@/, "");
      dashFinMeta.textContent = `Enable Banking (Read-Only) • revolut.me/${tag}`;
      if (revolutFinPill && tag) {
        revolutFinPill.href = `https://revolut.me/${encodeURIComponent(tag)}`;
      }
    }

    if (fin.status === "unconfigured") {
      dashBankAccounts.innerHTML = '<p class="muted small">Enable Banking is not configured.</p>';
      dashBankSpending.textContent = "";
      dashBankTxs.innerHTML = "";
      return;
    }
    if (fin.status === "error") {
      dashBankAccounts.innerHTML = `<p class="error-text">${escapeHtml(fin.error || "Banking error")}</p>`;
      return;
    }

    const accounts = fin.accounts || [];
    dashBankAccounts.innerHTML = accounts.length
      ? accounts
          .map((acc) => {
            const b0 = (acc.balances || [])[0];
            const balText = b0 ? `${b0.amount} ${b0.currency}` : acc.error || "No balance";
            return `<div class="dash-item dash-row">
              <div>
                <div class="dash-item-title">${escapeHtml(acc.bank || acc.name || "Account")}</div>
                <div class="muted small tabular">${escapeHtml(acc.iban || acc.country || "")}</div>
              </div>
              <strong class="dash-amount">${escapeHtml(balText)}</strong>
            </div>`;
          })
          .join("")
      : '<p class="muted small">No linked accounts found.</p>';

    const spending = fin.weekly_spending || {};
    const spendParts = Object.entries(spending).map(([cur, val]) => `${val.toFixed(2)} ${cur}`);
    dashBankSpending.classList.remove("hidden");
    dashBankSpending.textContent = spendParts.length
      ? `7-DAY SPENDING: ${spendParts.join(" • ")}`
      : "7-DAY SPENDING: 0.00";

    const txs = fin.recent_transactions || [];
    dashBankTxs.innerHTML = txs
      .slice(0, 8)
      .map((tx) => {
        const isCredit = String(tx.amount || "").startsWith("+");
        return `<div class="dash-item dash-row">
          <div>
            <div class="dash-item-title">${escapeHtml(tx.counterparty || "(unknown)")}</div>
            <div class="muted small tabular">${escapeHtml(tx.date || "")} • ${escapeHtml(tx.bank || "")}</div>
          </div>
          <span class="dash-amount small ${isCredit ? "dash-amount-in" : ""}">${escapeHtml(tx.amount)} ${escapeHtml(tx.currency)}</span>
        </div>`;
      })
      .join("");
  }

  async function loadDashboard() {
    if (!refreshDashboardBtn) return;
    refreshDashboardBtn.disabled = true;
    refreshDashboardBtn.textContent = "Loading…";
    try {
      const data = await apiFetch("/api/dashboard/overview");
      dashboardData = data;
      dashboardLoaded = true;
      renderDashboardCalendar(data.calendar);
      renderDashboardUniversity(data.university);
      renderDashboardFinances(data.finances);
    } catch (err) {
      dashCalMeta.textContent = `Dashboard error: ${err.message}`;
    } finally {
      refreshDashboardBtn.disabled = false;
      refreshDashboardBtn.textContent = "Refresh";
    }
  }

  // --- Tabs (URL hash synced for back/forward & deep links) ---

  function activateTab(target, pushHash = true) {
    const valid = ["briefing", "dashboard", "chat"].includes(target) ? target : "briefing";
    document.querySelectorAll(".tab-btn").forEach((b) => {
      const active = b.dataset.tab === valid;
      b.classList.toggle("active", active);
      b.setAttribute("aria-current", active ? "page" : "false");
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("hidden", panel.id !== `tab-${valid}`);
    });
    if (pushHash && window.location.hash !== `#${valid}`) {
      history.replaceState(null, "", `#${valid}`);
    }
    if (valid === "dashboard" && !dashboardLoaded) {
      loadDashboard();
    }
    if (valid === "chat" && !chatLoaded) {
      loadChatAndMonitors();
    }
  }

  const tabButtons = Array.from(document.querySelectorAll(".tab-btn"));
  tabButtons.forEach((btn, idx) => {
    btn.addEventListener("click", () => activateTab(btn.dataset.tab));
    btn.addEventListener("keydown", (e) => {
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
      e.preventDefault();
      const next = tabButtons[(idx + (e.key === "ArrowRight" ? 1 : tabButtons.length - 1)) % tabButtons.length];
      if (next) {
        next.focus();
        activateTab(next.dataset.tab);
      }
    });
  });

  window.addEventListener("hashchange", () => {
    const fromHash = (window.location.hash || "").replace(/^#/, "");
    if (fromHash) activateTab(fromHash, false);
  });

  // --- Phase 3: AI Chat & Proactive Monitors ---

  function renderChatState(messages, pendingActions) {
    if (!chatMessagesEl) return;
    if (!messages || !messages.length) {
      chatMessagesEl.innerHTML =
        '<p class="muted small">Ask Cortex about your calendar, Canvas, GitLab, unread mail, or bank balances.</p>';
    } else {
      chatMessagesEl.innerHTML = messages
        .map((m) => {
          const isUser = m.role === "user";
          const tools =
            !isUser && m.tools_used && m.tools_used.length
              ? `<div class="muted small">Tools: ${escapeHtml(m.tools_used.join(", "))}</div>`
              : "";
          return `<div class="chat-bubble ${isUser ? "chat-user" : "chat-assistant"}">
            ${isUser ? `<p>${escapeHtml(m.content)}</p>` : renderSimpleMarkdown(m.content)}
            ${tools}
          </div>`;
        })
        .join("");
      chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
    }

    if (!chatPendingEl) return;
    if (!pendingActions || !pendingActions.length) {
      chatPendingEl.innerHTML = "";
      return;
    }
    chatPendingEl.innerHTML = pendingActions
      .map(
        (act) => `<div class="callout">
          <strong>Approval Required:</strong>
          <p class="small">${escapeHtml(act.summary)}</p>
          <div class="btn-row">
            <button type="button" class="btn btn-primary btn-sm action-resolve-btn" data-id="${escapeHtml(act.action_id)}" data-approve="true">Approve</button>
            <button type="button" class="btn btn-ghost btn-sm action-resolve-btn" data-id="${escapeHtml(act.action_id)}" data-approve="false">Reject</button>
          </div>
        </div>`
      )
      .join("");

    chatPendingEl.querySelectorAll(".action-resolve-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const actionId = btn.dataset.id;
        const approved = btn.dataset.approve === "true";
        btn.disabled = true;
        try {
          const res = await apiFetch("/api/chat/actions/resolve", {
            method: "POST",
            body: JSON.stringify({ action_id: actionId, approved }),
          });
          showFeedback(chatFeedback, res.message || "Action resolved.");
          if (isDemoMode) {
            demoPendingActions = demoPendingActions.filter((a) => a.action_id !== actionId);
            demoChatMessages.push({
              role: "assistant",
              content: res.message || "Action resolved.",
              tools_used: approved ? ["create_calendar_event"] : [],
            });
            renderChatState(demoChatMessages, demoPendingActions);
          } else {
            await loadChatHistory();
          }
        } catch (err) {
          showFeedback(chatFeedback, `Action error: ${err.message}`, true);
        }
      });
    });
  }

  async function loadChatHistory() {
    try {
      const data = await apiFetch("/api/chat/history");
      if (isDemoMode) {
        demoChatMessages = listCopy(data.messages || []);
        demoPendingActions = listCopy(data.pending_actions || []);
        renderChatState(demoChatMessages, demoPendingActions);
      } else {
        renderChatState(data.messages || [], data.pending_actions || []);
      }
    } catch (err) {
      showFeedback(chatFeedback, `Chat load error: ${err.message}`, true);
    }
  }

  function listCopy(arr) {
    return Array.isArray(arr) ? arr.slice() : [];
  }

  function renderMonitorStatus(st) {
    if (!monitorBody || !st) return;
    const last = st.last_checked_at
      ? new Date(st.last_checked_at).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" })
      : "Never";
    const c = st.tracked_counts || {};
    monitorMeta.textContent = st.initialized ? `Last checked: ${last}` : "Not initialized yet — tap Enable Baseline";
    if (monitorRunBtn) {
      monitorRunBtn.textContent = st.initialized ? "Check Now" : "Enable Baseline";
    }
    const alerts = st.recent_alerts || [];
    const summaryHtml = `<div class="dash-item small muted">
      Tracked: ${c.canvas_announcements || 0} Canvas announcements • ${c.canvas_deadlines || 0} deadlines • ${c.gitlab_issues || 0} GitLab issues • ${c.incoming_transfers || 0} incoming transfers
    </div>`;
    const alertsHtml = alerts.length
      ? alerts
          .slice(0, 5)
          .map(
            (a) => `<div class="dash-item">
              <div class="dash-item-title">${escapeHtml((a.changes && a.changes[0] && a.changes[0].title) || "Change detected")}</div>
              <div class="muted small">${escapeHtml(String(a.detected_at || "").slice(0, 16).replace("T", " "))} • ${(a.changes || []).length} update(s)</div>
            </div>`
          )
          .join("")
      : '<p class="muted small">No proactive alerts triggered yet (notifications only fire when a real change occurs).</p>';
    monitorBody.innerHTML = summaryHtml + alertsHtml;
  }

  async function loadMonitorStatus() {
    try {
      const st = await apiFetch("/api/monitors/status");
      renderMonitorStatus(st);
    } catch (err) {
      if (monitorMeta) monitorMeta.textContent = `Monitor error: ${err.message}`;
    }
  }

  async function loadChatAndMonitors() {
    chatLoaded = true;
    await Promise.all([loadChatHistory(), loadMonitorStatus()]);
  }

  if (chatForm) {
    chatForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      chatFeedback.classList.add("hidden");
      const msg = chatInput.value.trim();
      if (!msg) return;
      chatSendBtn.disabled = true;
      chatSendBtn.textContent = "…";
      try {
        const res = await apiFetch("/api/chat/message", {
          method: "POST",
          body: JSON.stringify({ message: msg }),
        });
        chatInput.value = "";
        if (isDemoMode) {
          demoChatMessages.push({ role: "user", content: msg });
          if (res.reply) demoChatMessages.push(res.reply);
          renderChatState(demoChatMessages, demoPendingActions);
        } else {
          await loadChatHistory();
        }
      } catch (err) {
        showFeedback(chatFeedback, `Chat error: ${err.message}`, true);
      } finally {
        chatSendBtn.disabled = false;
        chatSendBtn.textContent = "Send";
      }
    });
  }

  document.querySelectorAll(".chat-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (chatInput && chatForm) {
        chatInput.value = btn.dataset.prompt || "";
        chatForm.requestSubmit();
      }
    });
  });

  if (chatClearBtn) {
    chatClearBtn.addEventListener("click", async () => {
      await apiFetch("/api/chat/history", { method: "DELETE" }).catch(() => {});
      demoChatMessages = [];
      demoPendingActions = [];
      renderChatState([], []);
    });
  }

  if (monitorRunBtn) {
    monitorRunBtn.addEventListener("click", async () => {
      monitorFeedback.classList.add("hidden");
      monitorRunBtn.disabled = true;
      monitorRunBtn.textContent = "Checking…";
      try {
        const res = await apiFetch("/api/monitors/run?send_push=false", { method: "POST" });
        const msg = res.baseline_initialized
          ? "Baseline initialized silently — future runs will alert on new changes."
          : res.changes_count > 0
            ? `Detected ${res.changes_count} new change(s)!`
            : "No new changes detected.";
        showFeedback(monitorFeedback, msg);
      } catch (err) {
        showFeedback(monitorFeedback, `Check error: ${err.message}`, true);
      } finally {
        monitorRunBtn.disabled = false;
        await loadMonitorStatus();
      }
    });
  }

  if (refreshDashboardBtn) {
    refreshDashboardBtn.addEventListener("click", loadDashboard);
  }

  if (toggleEventFormBtn && newEventForm) {
    toggleEventFormBtn.addEventListener("click", () => {
      const isHidden = newEventForm.classList.toggle("hidden");
      toggleEventFormBtn.setAttribute("aria-expanded", String(!isHidden));
      evConfirmBox.classList.add("hidden");
      evFeedback.classList.add("hidden");
      setDefaultEventTimes();
    });
  }

  if (newEventForm) {
    newEventForm.addEventListener("submit", (e) => {
      e.preventDefault();
      evFeedback.classList.add("hidden");
      const summary = evSummary.value.trim();
      const startIso = evStart.value;
      const endIso = evEnd.value;
      if (!summary || !startIso || !endIso) {
        showFeedback(evFeedback, "Please fill in title, start, and end time.", true);
        return;
      }
      pendingEventPayload = {
        summary,
        start_iso: startIso,
        end_iso: endIso,
        calendar_name: evCalendar.value || "",
        location: evLocation.value.trim(),
        description: evDescription.value.trim(),
        all_day: false,
        confirmed: true,
      };
      evConfirmSummary.textContent = `Confirm creating "${summary}" (${startIso.replace("T", " ")} → ${endIso.replace("T", " ")}) in ${pendingEventPayload.calendar_name || "Default iCloud Calendar"}?`;
      evConfirmBox.classList.remove("hidden");
    });
  }

  if (evConfirmCancelBtn) {
    evConfirmCancelBtn.addEventListener("click", () => {
      pendingEventPayload = null;
      evConfirmBox.classList.add("hidden");
    });
  }

  if (evConfirmSubmitBtn) {
    evConfirmSubmitBtn.addEventListener("click", async () => {
      if (!pendingEventPayload) return;
      evConfirmSubmitBtn.disabled = true;
      try {
        const res = await apiFetch("/api/dashboard/calendar/events", {
          method: "POST",
          body: JSON.stringify(pendingEventPayload),
        });
        pendingEventPayload = null;
        evConfirmBox.classList.add("hidden");
        newEventForm.reset();
        setDefaultEventTimes();
        showFeedback(evFeedback, `Saved "${res.event.summary}" to ${res.event.calendar || "iCloud"}!`);
        await loadDashboard();
      } catch (err) {
        showFeedback(evFeedback, `Could not create event: ${err.message}`, true);
      } finally {
        evConfirmSubmitBtn.disabled = false;
      }
    });
  }

  document.querySelectorAll(".quick-amt-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (qrAmount) qrAmount.value = btn.dataset.amt || "10";
      if (qrCurrency) qrCurrency.value = "EUR";
      if (qrMode) qrMode.value = "revolut";
      if (paymentQrForm) paymentQrForm.requestSubmit();
    });
  });

  if (paymentQrForm) {
    paymentQrForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      qrFeedback.classList.add("hidden");
      const amount = parseFloat(qrAmount.value);
      if (!amount || amount <= 0) {
        showFeedback(qrFeedback, "Enter a valid amount greater than 0.", true);
        return;
      }
      try {
        const res = await apiFetch("/api/dashboard/payment-qr", {
          method: "POST",
          body: JSON.stringify({
            amount,
            currency: qrCurrency.value,
            note: qrNote.value.trim(),
            mode: qrMode.value,
          }),
        });
        qrImage.src = res.qr_data_url;
        lastQrUrl = res.url || res.payload || "";
        const safeUrl = safeHttpUrl(res.url);
        if (safeUrl) {
          qrLink.href = safeUrl;
          qrLink.textContent = safeUrl;
          qrLink.classList.remove("hidden");
        } else {
          qrLink.classList.add("hidden");
        }
        qrResult.classList.remove("hidden");
      } catch (err) {
        showFeedback(qrFeedback, `QR error: ${err.message}`, true);
      }
    });
  }

  if (qrCopyBtn) {
    qrCopyBtn.addEventListener("click", async () => {
      if (!lastQrUrl) return;
      try {
        await navigator.clipboard.writeText(lastQrUrl);
        showFeedback(qrFeedback, "Copied payment link to clipboard!");
      } catch (_err) {
        showFeedback(qrFeedback, lastQrUrl);
      }
    });
  }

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
      await bootstrapAuthenticated("owner");
    } catch (err) {
      showFeedback(loginError, err.message, true);
    } finally {
      loginBtn.disabled = false;
    }
  });

  if (demoLoginBtn) {
    demoLoginBtn.addEventListener("click", async () => {
      loginError.classList.add("hidden");
      demoLoginBtn.disabled = true;
      if (apiBaseInput) {
        saveApiBaseUrl(apiBaseInput.value);
      }
      try {
        const res = await apiFetch("/api/auth/demo", {
          method: "POST",
          overrideToken: "",
          body: JSON.stringify({}),
        });
        saveToken(res.demo_token || "");
        await bootstrapAuthenticated("demo");
      } catch (err) {
        showFeedback(loginError, err.message, true);
      } finally {
        demoLoginBtn.disabled = false;
      }
    });
  }

  logoutBtn.addEventListener("click", async () => {
    await apiFetch("/api/auth/logout", { method: "POST" }).catch(() => {});
    saveToken("");
    isDemoMode = false;
    dashboardLoaded = false;
    chatLoaded = false;
    if (demoModeBanner) demoModeBanner.classList.add("hidden");
    showLogin();
  });

  if (coldStartDismiss && coldStartBanner) {
    coldStartDismiss.addEventListener("click", () => {
      coldStartBanner.classList.add("hidden");
    });
  }

  enablePushBtn.addEventListener("click", enablePush);
  disablePushBtn.addEventListener("click", disablePush);
  testPushBtn.addEventListener("click", sendTestPush);
  refreshBriefingBtn.addEventListener("click", refreshBriefing);

  // --- Bootstrap ---

  async function bootstrapAuthenticated(mode = "owner") {
    isDemoMode = mode === "demo";
    dashboardLoaded = false;
    chatLoaded = false;
    if (demoModeBanner) {
      demoModeBanner.classList.toggle("hidden", !isDemoMode);
    }
    if (logoutBtn) {
      logoutBtn.textContent = isDemoMode ? "Exit Demo" : "Sign Out";
    }
    showApp();
    const initialTab = (window.location.hash || "").replace(/^#/, "");
    if (initialTab && ["briefing", "dashboard", "chat"].includes(initialTab)) {
      activateTab(initialTab, false);
    }
    await Promise.all([loadStatus(), loadBriefing(), initPushState()]);
  }

  async function init() {
    try {
      const me = await apiFetch("/api/auth/me");
      if (demoLoginWrap) {
        demoLoginWrap.classList.toggle("hidden", me.demo_enabled === false);
      }
      if (me.authenticated) {
        await bootstrapAuthenticated(me.mode || "owner");
      } else {
        showLogin(
          me.auth_configured
            ? ""
            : "API_TOKEN (or APP_ACCESS_PIN) is not configured on the server yet."
        );
      }
    } catch (err) {
      showLogin(`Connection error: ${err.message}`);
    }
  }

  init();
})();
