(function () {
  "use strict";

  const API_BASE = "/api";
  const STORAGE_KEY = "revived_session_id";
  const OPEN_KEY = "revived_chat_open";
  const SPEAKER_KEY = "revived_speaker_enabled";
  const widgetParams = new URLSearchParams(window.location.search);
  const requestedTeaserDelay = Number(widgetParams.get("teaser_delay"));
  const requestedTeaserSeconds = Number(widgetParams.get("teaser_seconds"));
  const requestedTeaserMinutes = Number(widgetParams.get("teaser_minutes"));
  const TEASER_DELAY_MS = Number.isFinite(requestedTeaserDelay)
    ? Math.min(60000, Math.max(0, requestedTeaserDelay))
    : 650;
  const TEASER_DURATION_MS = widgetParams.has("teaser_seconds") && Number.isFinite(requestedTeaserSeconds)
    ? Math.min(3600, Math.max(3, requestedTeaserSeconds)) * 1000
    : (Number.isFinite(requestedTeaserMinutes)
        ? Math.min(60, Math.max(1, requestedTeaserMinutes))
        : 0.25) * 60 * 1000;
  const root = document.getElementById("rwd-chat-root");
  if (!root) return;

  const isEmbedded = window.self !== window.top;
  let parentReady = false;

  const storage = {
    get(key) {
      try { return window.sessionStorage.getItem(key); }
      catch (_) { return null; }
    },
    set(key, value) {
      try { window.sessionStorage.setItem(key, value); }
      catch (_) { /* Some privacy modes block third-party storage. */ }
    },
    remove(key) {
      try { window.sessionStorage.removeItem(key); }
      catch (_) {}
    }
  };

  const notifyParentSize = (open, teaser = false) => {
    if (!isEmbedded) return;
    // Only layout state is shared. The parent validates event.source and origin.
    window.parent.postMessage({ type: "revived-chat-frame", open: Boolean(open), teaser: Boolean(teaser) }, "*");
  };

  const notifyWidgetReady = (open, teaser = false) => {
    if (!isEmbedded) return;
    window.parent.postMessage({ type: "revived-widget-ready", open: Boolean(open), teaser: Boolean(teaser) }, "*");
  };

  window.addEventListener("message", (event) => {
    if (event.source !== window.parent) return;
    const data = event.data || {};
    if (data.type === "revived-parent-ready" || data.type === "revived-parent-resize-complete") {
      parentReady = true;
    }
  });

  const ICONS = {
    chat: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H8l-4 4V5z"/></svg>`,
    close: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>`,
    plus: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>`,
    speaker: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9v6h4l5 4V5L8 9H4z"/><path d="M16 9c1.3 1.7 1.3 4.3 0 6M18.5 6.5c3.2 3.2 3.2 7.8 0 11"/></svg>`,
    mic: `<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="3" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3M9 21h6"/></svg>`,
    paperclip: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5 12.5 20a6 6 0 0 1-8.5-8.5l9-9a4 4 0 0 1 5.7 5.7l-9.1 9.1a2 2 0 0 1-2.8-2.8l8.2-8.2"/></svg>`,
    send: `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m3 3 18 9-18 9 4-9-4-9zM7 12h14"/></svg>`,
    window: `<svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="1"/><path d="M12 3v18M4 12h16"/></svg>`,
    door: `<svg viewBox="0 0 24 24"><path d="M5 21V3h13v18M9 12h.01M3 21h18"/></svg>`,
    glass: `<svg viewBox="0 0 24 24"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="m8 8 4-3M9 13l7-5"/></svg>`,
    tools: `<svg viewBox="0 0 24 24"><path d="m14 7 3-3 3 3-3 3M4 20l8-8M5 6l13 13M4 4l4 1-3 3-1-4z"/></svg>`,
    help: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.7 2.7 0 1 1 4.8 1.7c-.9.9-2.3 1.4-2.3 3M12 17h.01"/></svg>`,
    mapPin: `<svg viewBox="0 0 24 24"><path d="M20 10c0 5-8 11-8 11S4 15 4 10a8 8 0 1 1 16 0z"/><circle cx="12" cy="10" r="2.5"/></svg>`,
    projects: `<svg viewBox="0 0 24 24"><path d="M4 20V7h6v13M10 20V4h6v16M16 20v-9h4v9M2 20h20"/></svg>`,
    info: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7h.01"/></svg>`,
    alert: `<svg viewBox="0 0 24 24"><path d="M12 3 2.5 20h19L12 3zM12 9v5M12 17h.01"/></svg>`,
    check: `<svg viewBox="0 0 24 24"><path d="m5 12 4 4L19 6"/></svg>`,
    phone: `<svg viewBox="0 0 24 24"><path d="M5 3h4l2 5-3 2a16 16 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 21 3 14 3 5c0-1 1-2 2-2z"/></svg>`,
    email: `<svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/></svg>`,
    clock: `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`,
  };

  const STATE_OPTIONS = [
    ["AL","Alabama"],["AK","Alaska"],["AZ","Arizona"],["AR","Arkansas"],["CA","California"],
    ["CO","Colorado"],["CT","Connecticut"],["DE","Delaware"],["FL","Florida"],["GA","Georgia"],
    ["HI","Hawaii"],["ID","Idaho"],["IL","Illinois"],["IN","Indiana"],["IA","Iowa"],
    ["KS","Kansas"],["KY","Kentucky"],["LA","Louisiana"],["ME","Maine"],["MD","Maryland"],
    ["MA","Massachusetts"],["MI","Michigan"],["MN","Minnesota"],["MS","Mississippi"],["MO","Missouri"],
    ["MT","Montana"],["NE","Nebraska"],["NV","Nevada"],["NH","New Hampshire"],["NJ","New Jersey"],
    ["NM","New Mexico"],["NY","New York"],["NC","North Carolina"],["ND","North Dakota"],["OH","Ohio"],
    ["OK","Oklahoma"],["OR","Oregon"],["PA","Pennsylvania"],["RI","Rhode Island"],["SC","South Carolina"],
    ["SD","South Dakota"],["TN","Tennessee"],["TX","Texas"],["UT","Utah"],["VT","Vermont"],
    ["VA","Virginia"],["WA","Washington"],["WV","West Virginia"],["WI","Wisconsin"],["WY","Wyoming"],["DC","District of Columbia"]
  ];


  const MENU_COPY = {
    "Request a Free Estimate": ["Estimate", "Tell us what needs attention and share your project details.", ICONS.tools],
    "Window Services": ["Window Services", "Installation, replacement, repair, frames, screens, rot, and storm windows.", ICONS.window],
    "Door Services": ["Door Services", "Entry, exterior, storm, patio, and sliding glass door help.", ICONS.door],
    "Urgent Repair Help": ["Urgent Repair", "Unsecured openings, exposed glass, board-up, or active water entry.", ICONS.alert],
    "Recent Projects": ["Recent Projects", "Explore completed Revived window and door work.", ICONS.projects],
    "Service Areas": ["Service Areas", "Check primary, extended, and review-required locations.", ICONS.mapPin],
    "Contact Revived": ["Contact Revived", "Send your name, email or phone, and a short message.", ICONS.phone],
  };

  root.innerHTML = `
    <aside class="rwd-bubble-teaser" id="rwd-bubble-teaser" hidden aria-label="Revived chatbot invitation">
      <button class="rwd-bubble-teaser-main" id="rwd-bubble-teaser-main" type="button">
        <img src="/static/img/revived/revived-logo-transparent.png" alt="">
        <span><strong>Need window or door help?</strong><small>Ask a question or request a free estimate.</small></span>
      </button>
      <button class="rwd-bubble-teaser-close" id="rwd-bubble-teaser-close" type="button" aria-label="Hide chat invitation">${ICONS.close}</button>
    </aside>
    <button class="rwd-bubble" id="rwd-bubble" type="button" aria-label="Open Revived Service Assistant">
      <img class="rwd-bubble-logo" src="/static/img/revived/revived-logo-transparent.png" alt="Revived Windows and Doors">
      <span class="rwd-dot"></span>
    </button>
    <section class="rwd-window" id="rwd-window" aria-label="Revived Windows and Doors Service Assistant">
      <header class="rwd-header">
        <img class="rwd-brand-logo" src="/static/img/revived/revived-logo-transparent.png" alt="Revived Windows and Doors">
        <div class="rwd-header-info">
          <div class="rwd-header-title">Service Assistant</div>
          <div class="rwd-header-status"><span class="dot"></span><span id="rwd-office-status">Online</span></div>
        </div>
        <div class="rwd-header-actions">
          <button id="rwd-speaker" type="button" title="Read answers aloud" aria-label="Read answers aloud">${ICONS.speaker}</button>
          <button id="rwd-newchat" type="button" title="Start new chat" aria-label="Start new chat">${ICONS.plus}</button>
          <button id="rwd-close" type="button" title="Close chat" aria-label="Close chat">${ICONS.close}</button>
        </div>
      </header>
      <div class="rwd-progress-wrap" id="rwd-progress-wrap" hidden>
        <div class="rwd-progress-meta"><span id="rwd-progress-label"></span><span id="rwd-progress-count"></span></div>
        <div class="rwd-progress-track"><span id="rwd-progress-bar"></span></div>
      </div>
      <div class="rwd-attachment-panel" id="rwd-attachment-panel" hidden>
        <button type="button" data-attach-action="file">Upload a project photo or document</button>
        <button type="button" data-attach-action="link">Add a reference link</button>
      </div>
      <div class="rwd-messages" id="rwd-messages" aria-live="polite"></div>
      <div class="rwd-action-dock" id="rwd-action-dock">
        <div class="rwd-options" id="rwd-options"></div>
        <div class="rwd-input-area" id="rwd-input-area"></div>
      </div>
    </section>
    <div class="rwd-modal-backdrop" id="rwd-modal" hidden>
      <div class="rwd-modal-card" role="dialog" aria-modal="true">
        <h3>Start a new chat?</h3>
        <p>The current form will be cleared. A submitted service request remains stored securely.</p>
        <div class="rwd-modal-actions">
          <button class="secondary" id="rwd-modal-cancel">Keep Current Chat</button>
          <button class="primary" id="rwd-modal-confirm">Start New Chat</button>
        </div>
      </div>
    </div>
    <input type="file" id="rwd-global-file" hidden accept=".pdf,.jpg,.jpeg,.png,.webp,.doc,.docx,.xls,.xlsx,.txt">
  `;

  const $ = (id) => document.getElementById(id);
  const bubble = $("rwd-bubble");
  const teaser = $("rwd-bubble-teaser");
  const win = $("rwd-window");
  const messagesEl = $("rwd-messages");
  const optionsEl = $("rwd-options");
  const inputArea = $("rwd-input-area");
  const attachmentPanel = $("rwd-attachment-panel");
  const modal = $("rwd-modal");

  let sessionId = storage.get(STORAGE_KEY) || null;
  let currentStep = null;
  let currentInputType = null;
  let currentTurn = null;
  let speakerEnabled = storage.get(SPEAKER_KEY) === "1";
  let speechRecognition = null;
  let teaserVisible = false;
  let teaserHideTimer = null;

  setOfficeStatus();
  updateSpeakerButton();
  // Always load as the requested icon-only view. The conversation itself is
  // preserved, but the panel opens only after the visitor clicks the launcher.
  storage.set(OPEN_KEY, "0");
  notifyWidgetReady(false, false);
  notifyParentSize(false, false);

  bubble.addEventListener("click", openChat);
  $("rwd-bubble-teaser-main").addEventListener("click", openChat);
  $("rwd-bubble-teaser-close").addEventListener("click", hideTeaser);
  $("rwd-close").addEventListener("click", closeChat);
  $("rwd-newchat").addEventListener("click", () => { modal.hidden = false; });
  $("rwd-modal-cancel").addEventListener("click", () => { modal.hidden = true; });
  $("rwd-modal-confirm").addEventListener("click", startNewChat);
  $("rwd-speaker").addEventListener("click", toggleSpeaker);
  attachmentPanel.addEventListener("click", handleAttachmentAction);
  $("rwd-global-file").addEventListener("change", (event) => uploadFile(event.target.files[0], event.target.dataset.category || "Project Photo"));
  window.addEventListener("load", () => {
    notifyWidgetReady(win.classList.contains("open"), teaserVisible);
    window.setTimeout(showTeaser, TEASER_DELAY_MS);
  });
  window.addEventListener("resize", () => notifyParentSize(win.classList.contains("open"), teaserVisible));

  function setOfficeStatus() {
    $("rwd-office-status").textContent = "Online";
  }

  function showTeaser() {
    if (win.classList.contains("open") || !teaser) return;
    if (teaserHideTimer) window.clearTimeout(teaserHideTimer);
    teaser.hidden = false;
    teaserVisible = true;
    bubble.classList.add("rwd-bubble-pop");
    requestAnimationFrame(() => teaser.classList.add("visible"));
    notifyParentSize(false, true);
    teaserHideTimer = window.setTimeout(() => hideTeaser(), TEASER_DURATION_MS);
  }

  function hideTeaser(event) {
    if (event) event.stopPropagation();
    if (teaserHideTimer) {
      window.clearTimeout(teaserHideTimer);
      teaserHideTimer = null;
    }
    if (!teaser) return;
    teaser.classList.remove("visible");
    teaserVisible = false;
    bubble.classList.remove("rwd-bubble-pop");
    window.setTimeout(() => { teaser.hidden = true; }, 180);
    notifyParentSize(false, false);
  }

  function openChat() {
    hideTeaser();
    bubble.hidden = true;
    win.classList.add("open");
    document.body.classList.add("rwd-chat-open");
    notifyParentSize(true, false);
    storage.set(OPEN_KEY, "1");
    if (!sessionId || messagesEl.children.length === 0) startChat();
  }

  function closeChat() {
    win.classList.remove("open");
    document.body.classList.remove("rwd-chat-open");
    bubble.hidden = false;
    notifyParentSize(false, false);
    storage.set(OPEN_KEY, "0");
    window.speechSynthesis?.cancel();
  }

  async function apiFetch(url, options) {
    let response;
    try {
      response = await fetch(url, options);
    } catch (_) {
      const error = new Error("The chatbot could not reach the server. Please check your connection and try again.");
      appendMessage("bot", error.message, "error");
      throw error;
    }
    const contentType = response.headers.get("content-type") || "";
    let data = {};
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      const text = await response.text();
      data = { error: response.status === 413 ? "That upload is larger than the allowed file size." : (text || "The action could not be completed.") };
    }
    if (!response.ok) {
      const error = Object.assign(new Error(data.error || "The action could not be completed."), { data });
      appendMessage("bot", error.message, "error");
      throw error;
    }
    return data;
  }

  async function startChat() {
    try {
      const data = await apiFetch(`${API_BASE}/chat/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId }),
      });
      sessionId = data.session_id;
      storage.set(STORAGE_KEY, sessionId);
      messagesEl.innerHTML = "";
      if (data.history?.length) {
        data.history.forEach((message) => appendMessage(message.sender, message.content, message.validation_status === "invalid" ? "error" : ""));
      }
      renderBotTurn(data, !data.history?.length);
    } catch (_) { /* rendered */ }
  }

  async function startNewChat() {
    modal.hidden = true;
    window.speechSynthesis?.cancel();
    try {
      const data = await apiFetch(`${API_BASE}/chat/new`, { method: "POST" });
      sessionId = data.session_id;
      storage.set(STORAGE_KEY, sessionId);
      messagesEl.innerHTML = "";
      optionsEl.innerHTML = "";
      inputArea.innerHTML = "";
      renderBotTurn(data, true);
    } catch (_) { /* rendered */ }
  }

  async function sendMessage(payload) {
    try {
      return await apiFetch(`${API_BASE}/chat/message`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, ...payload }),
      });
    } catch (error) {
      if (error.data?.suggestion) renderSuggestionButtons(error.data.suggestion);
      return null;
    }
  }

  function appendMessage(sender, text, cls) {
    if (!text) return;
    const div = document.createElement("div");
    div.className = `rwd-msg ${sender}${cls ? " " + cls : ""}`;
    div.textContent = text;
    messagesEl.appendChild(div);
    requestAnimationFrame(() => { messagesEl.scrollTop = messagesEl.scrollHeight; });
  }

  function showTypingIndicator() {
    const indicator = document.createElement("div");
    indicator.className = "rwd-typing";
    indicator.innerHTML = "<span></span><span></span><span></span>";
    messagesEl.appendChild(indicator);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    return indicator;
  }

  function renderBotTurn(data, appendPrompt = true) {
    currentStep = data.step;
    currentInputType = data.input_type;
    currentTurn = data;
    optionsEl.innerHTML = "";
    inputArea.innerHTML = "";
    win.classList.toggle("welcome-screen", data.input_type === "welcome_menu");
    win.classList.toggle("faq-screen", data.input_type === "faq_questions" || data.step === "faq_after_answer");
    win.classList.toggle("contact-screen", data.input_type === "contact_form");
    updateProgress(data.progress);

    const finish = () => {
      if (appendPrompt && data.prompt && data.input_type !== "welcome_menu") {
        appendMessage("bot", data.prompt);
        if (speakerEnabled) speakText(data.prompt);
      }
      renderInputForType(data);
      if (shouldRenderOptions(data)) renderOptionButtons(data.options || []);
    };

    if (appendPrompt && data.prompt && data.input_type !== "welcome_menu") {
      const typing = showTypingIndicator();
      setTimeout(() => { typing.remove(); finish(); }, 100);
    } else {
      finish();
    }
  }

  function shouldRenderOptions(data) {
    return data.options?.length && ["buttons", "faq_questions", "projects", "locations", "articles"].includes(data.input_type);
  }

  function updateProgress(progress) {
    const wrap = $("rwd-progress-wrap");
    if (!progress) { wrap.hidden = true; return; }
    wrap.hidden = false;
    $("rwd-progress-label").textContent = progress.label;
    $("rwd-progress-count").textContent = `${progress.current} of ${progress.total}`;
    $("rwd-progress-bar").style.width = `${progress.percent}%`;
  }

  function renderInputForType(data) {
    const type = data.input_type;
    if (type === "welcome_menu") return renderWelcomeMenu(data.options || []);
    if (type === "service_cards") return renderServiceCards(data.options || []);
    if (type === "projects") return renderProjects(data.projects || []);
    if (type === "locations") return renderLocations(data.locations || []);
    if (type === "articles") return renderArticles(data.articles || []);
    if (type === "contact_form") return renderContactForm(data);
    if (type === "location") return renderLocationForm();
    if (type === "contact_preference") return renderContactPreference(data);
    if (type === "attachment_optional") return renderAttachmentStep();
    if (type === "consent") return renderConsent();
    if (type === "review") return renderReview(data.review_data || data.state_preview || {});
    if (type === "terminal") return renderTerminal(data);
    if (["text", "email", "phone", "verification_code", "text_optional"].includes(type)) return renderTextInput(type);
  }

  function renderWelcomeMenu(options) {
    inputArea.innerHTML = `<div class="rwd-menu-groups"><div class="rwd-welcome-intro"><strong>Welcome to Revived</strong><span>Window, door, glass, skylight, and screen project help</span></div></div>`;
    const container = inputArea.firstElementChild;
    const sections = [
      ["Start a Project", ["Request a Free Estimate", "Window Services", "Door Services", "Urgent Repair Help"]],
      ["Explore and Get Help", ["Recent Projects", "Service Areas", "Contact Revived"]],
    ];
    sections.forEach(([title, items]) => {
      const section = document.createElement("section");
      section.className = "rwd-menu-section";
      section.innerHTML = `<h3>${escapeHtml(title)}</h3><div class="rwd-menu-grid"></div>`;
      const grid = section.querySelector(".rwd-menu-grid");
      items.filter((item) => options.includes(item)).forEach((option) => {
        const [label, description, icon] = MENU_COPY[option] || [option, "", ICONS.info];
        const button = document.createElement("button");
        button.type = "button";
        button.innerHTML = `<span class="rwd-menu-icon">${icon}</span><span class="rwd-menu-title">${escapeHtml(label)}</span><small>${escapeHtml(description)}</small>`;
        button.addEventListener("click", () => chooseOption(option));
        grid.appendChild(button);
      });
      container.appendChild(section);
    });

    // V9.8: The welcome screen intentionally contains button cards only.
    inputArea.scrollTop = 0;
  }

  function renderServiceCards(options) {
    inputArea.innerHTML = `<div class="rwd-condition-grid"></div>`;
    const grid = inputArea.firstElementChild;
    options.forEach((option) => {
      const button = document.createElement("button");
      button.type = "button";
      const detail = serviceDetail(option);
      button.innerHTML = `<strong>${escapeHtml(option)}</strong><span>${escapeHtml(detail)}</span>`;
      button.addEventListener("click", () => chooseOption(option));
      grid.appendChild(button);
    });
  }

  function serviceDetail(option) {
    const value = option.toLowerCase();
    if (value.includes("window cleaning")) return "Interior, exterior, recurring, residential, and storefront window cleaning questions.";
    if (value.includes("not sure")) return "Share the symptoms and the Revived team can review the request.";
    if (value.includes("installation")) return "New installation, opening details, material preferences, and measurements.";
    if (value.includes("replacement")) return "Replace an existing window, door, glass unit, or frame.";
    if (value.includes("repair") || value.includes("rot")) return "Describe damage, operation, water entry, security, or visible rot.";
    if (value.includes("board")) return "Short urgent flow for an unsecured opening or exposed glass.";
    return "Provide project details, photos, location, and preferred callback time.";
  }

  function renderOptionButtons(options) {
    optionsEl.innerHTML = "";
    options.forEach((option) => {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = option;
      if (option.startsWith("Yes") || option.startsWith("Start My")) button.classList.add("rwd-option-primary");
      if (option.startsWith("No") || option.startsWith("Back") || option.startsWith("Return")) button.classList.add("rwd-option-secondary");
      if (option.includes("Pricing") || option.includes("Warranty")) button.classList.add("rwd-option-topic");
      button.addEventListener("click", () => chooseOption(option));
      optionsEl.appendChild(button);
    });
  }

  function renderSuggestionButtons(suggestion) {
    optionsEl.innerHTML = "";
    const button = document.createElement("button");
    button.textContent = `Use ${suggestion}`;
    button.addEventListener("click", () => {
      const input = $("rwd-text-input");
      if (input) { input.value = suggestion; input.focus(); }
    });
    optionsEl.appendChild(button);
  }

  async function chooseOption(option) {
    appendMessage("user", option);
    const result = await sendMessage({ input: option });
    if (result) renderBotTurn(result);
  }

  function renderProjects(projects) {
    const container = document.createElement("div");
    container.className = "rwd-property-grid";
    projects.forEach((project) => {
      const image = project.image_paths?.[0] || "/static/img/revived/window-project-wide.jpg";
      const card = document.createElement("article");
      card.className = "rwd-project-card";
      card.innerHTML = `<img src="${escapeAttribute(image)}" alt="${escapeAttribute(project.title)}"><div><span class="rwd-kicker">${escapeHtml(project.project_category || "Revived Project")}</span><strong>${escapeHtml(project.title)}</strong><small>${escapeHtml(project.public_location || "North Georgia")}</small><p>${escapeHtml(project.description || "Completed window or door work by Revived Windows and Doors LLC.")}</p></div>`;
      container.appendChild(card);
    });
    if (!projects.length) container.innerHTML = `<article><strong>Projects are being prepared.</strong><p>Use Request a Free Estimate to discuss a similar project.</p></article>`;
    inputArea.appendChild(container);
  }

  function renderLocations(locations) {
    const container = document.createElement("div");
    container.className = "rwd-location-grid";
    locations.forEach((location) => {
      const card = document.createElement("article");
      card.innerHTML = `<span class="rwd-kicker">${escapeHtml(location.service_tier || "Service Area")}</span><strong>${escapeHtml(location.city)}, ${escapeHtml(location.state)}</strong><small>${escapeHtml(location.county || "Georgia")}</small><p>${escapeHtml(location.description || "Service availability is confirmed after project review.")}</p>`;
      container.appendChild(card);
    });
    inputArea.appendChild(container);
  }

  function renderArticles(articles) {
    const container = document.createElement("div");
    container.className = "rwd-location-grid";
    articles.forEach((article) => {
      const card = document.createElement("article");
      card.innerHTML = `<span class="rwd-kicker">Helpful Article</span><strong>${escapeHtml(article.title)}</strong><p>${escapeHtml(article.summary)}</p><p><a class="rwd-review-link" href="${escapeAttribute(article.url)}" target="_blank" rel="noopener">Read article</a></p>`;
      container.appendChild(card);
    });
    inputArea.appendChild(container);
  }

  function renderContactForm(data = {}) {
    const serviceName = data?.state_preview?.service_type || "";
    const isWindowCleaning = serviceName === "Window Cleaning Services";
    const formTitle = isWindowCleaning ? "Window Cleaning Enquiry" : "How can we help?";
    const formHelp = isWindowCleaning
      ? "Enter your name, email or phone number, and any window cleaning details."
      : "Enter your name, at least one contact method, and a short message.";
    const detailsPlaceholder = isWindowCleaning
      ? "Tell us whether you need residential or commercial cleaning, inside, outside, or both, and your preferred schedule."
      : "Tell us what you need, what happened, or the best way we can assist you.";
    inputArea.innerHTML = `
      <section class="rwd-contact-form-card">
        <div class="rwd-contact-form-heading">
          <span class="rwd-contact-form-icon">${ICONS.phone}</span>
          <div>
            <span class="rwd-contact-eyebrow">Contact the Revived team</span>
            <strong>${escapeHtml(formTitle)}</strong>
            <small>${escapeHtml(formHelp)}</small>
          </div>
        </div>
        <div class="rwd-contact-form-grid">
          <label class="rwd-contact-full">Full name<span>Required</span><input id="rwd-contact-name" type="text" autocomplete="name" maxlength="120" placeholder="First and last name"></label>
          <label>Email address<span>Email or phone required</span><input id="rwd-contact-email" type="email" autocomplete="email" maxlength="255" placeholder="name@example.com"></label>
          <label>Phone number<span>Email or phone required</span><input id="rwd-contact-phone" type="tel" autocomplete="tel" maxlength="24" placeholder="(770) 555-0184"></label>
          <label class="rwd-contact-full">How can we help?<span>Required</span><textarea id="rwd-contact-details" maxlength="3000" rows="5" placeholder="${escapeAttribute(detailsPlaceholder)}"></textarea></label>
          <label class="rwd-contact-consent rwd-contact-full"><input id="rwd-contact-consent" type="checkbox"> <span>I agree that Revived Windows and Doors may contact me about this enquiry.</span></label>
          <button type="button" class="rwd-primary-action rwd-contact-full" id="rwd-contact-submit">Send My Message</button>
          <small class="rwd-contact-privacy rwd-contact-full">Only your enquiry details are sent to the Revived team.</small>
        </div>
      </section>
    `;

    const submit = async () => {
      const contactRequest = {
        full_name: value("rwd-contact-name"),
        email: value("rwd-contact-email"),
        phone: value("rwd-contact-phone"),
        details: value("rwd-contact-details"),
        consent_service: checked("rwd-contact-consent"),
      };
      if (!contactRequest.full_name) return inlineError("Please enter your full name.");
      if (!contactRequest.email && !contactRequest.phone) return inlineError("Please enter an email address or phone number.");
      if (contactRequest.details.length < 8) return inlineError("Please add a few details about how we can help.");
      if (!contactRequest.consent_service) return inlineError("Please allow the Revived team to contact you about this enquiry.");

      const button = $("rwd-contact-submit");
      button.disabled = true;
      button.textContent = "Sending…";
      appendMessage("user", "Contact details submitted");
      const result = await sendMessage({ contact_request: contactRequest });
      if (result) {
        renderBotTurn(result);
      } else {
        button.disabled = false;
        button.textContent = "Send My Message";
      }
    };

    $("rwd-contact-submit").addEventListener("click", submit);
    setTimeout(() => $("rwd-contact-name")?.focus(), 50);
  }

  function renderLocationForm() {
    inputArea.innerHTML = formCard(`
      <div class="rwd-location-guide rwd-full"><strong>Project location</strong><span>Enter only the city and state. The Revived team can confirm the exact address during follow-up.</span></div>
      <label>City<input id="rwd-loc-city" autocomplete="address-level2" placeholder="Adairsville"></label>
      <label>State<select id="rwd-loc-state" autocomplete="address-level1">${STATE_OPTIONS.map(([code, name]) => `<option value="${code}" ${code === "GA" ? "selected" : ""}>${name}</option>`).join("")}</select></label>
      ${continueButton("rwd-loc-submit", "Continue")}
    `);
    $("rwd-loc-submit").addEventListener("click", async () => {
      const location = { city: value("rwd-loc-city"), state: value("rwd-loc-state") };
      if (!location.city || !location.state) return inlineError("City and state are required.");
      appendMessage("user", `${location.city}, ${location.state}`);
      const result = await sendMessage({ location });
      if (result) renderBotTurn(result);
    });
  }

  function renderContactPreference(data) {
    inputArea.innerHTML = formCard(`
      <label>Contact method<select id="rwd-method">${(data.methods || []).map((item) => `<option>${escapeHtml(item)}</option>`).join("")}</select></label>
      <label>Preferred day<select id="rwd-day">${(data.days || []).map((item) => `<option>${escapeHtml(item)}</option>`).join("")}</select></label>
      <label>Preferred time<select id="rwd-time">${(data.times || []).map((item) => `<option>${escapeHtml(item)}</option>`).join("")}</select></label>
      <label>Time zone<select id="rwd-zone">${(data.time_zones || []).map((item) => `<option ${item === "Eastern Time" ? "selected" : ""}>${escapeHtml(item)}</option>`).join("")}</select></label>
      <div class="rwd-full rwd-location-guide"><strong>Callback preference</strong><span>This is a requested contact window, not a confirmed appointment.</span></div>
      ${continueButton("rwd-pref-submit")}
    `);
    $("rwd-pref-submit").addEventListener("click", async () => {
      const pref = { method: value("rwd-method"), day: value("rwd-day"), time: value("rwd-time"), time_zone: value("rwd-zone") };
      appendMessage("user", `${pref.method} · ${pref.day}, ${pref.time} (${pref.time_zone})`);
      const result = await sendMessage({ contact_preference: pref });
      if (result) renderBotTurn(result);
    });
  }

  function renderAttachmentStep() {
    inputArea.innerHTML = formCard(`
      <div class="rwd-full rwd-location-guide"><strong>Helpful photo set</strong><span>Upload a full view, a close-up of the damage, and the surrounding frame when safely possible. Never climb or handle exposed broken glass for a photo.</span></div>
      <label>File category<select id="rwd-upload-category"><option>Full Window or Door Photo</option><option>Close-Up Damage</option><option>Frame or Jamb</option><option>Broken Glass</option><option>Water or Rot Damage</option><option>Skylight</option><option>Screen</option><option>Measurements or Report</option><option>Other</option></select></label>
      <label><span>&nbsp;</span><button type="button" class="rwd-secondary-action" id="rwd-upload-button">Choose File</button></label>
      <button class="rwd-primary-action rwd-full" id="rwd-attachment-continue" type="button">Continue to Consent</button>
    `);
    $("rwd-upload-button").addEventListener("click", () => {
      $("rwd-global-file").dataset.category = value("rwd-upload-category") || "Project Photo";
      $("rwd-global-file").click();
    });
    $("rwd-attachment-continue").addEventListener("click", async () => {
      appendMessage("user", "Continue");
      const result = await sendMessage({ input: "continue" });
      if (result) renderBotTurn(result);
    });
  }

  function renderConsent() {
    inputArea.innerHTML = formCard(`
      <div class="rwd-full rwd-consent-list">
        <label><input type="checkbox" id="rwd-consent-service"> I agree that Revived Windows and Doors may contact me by phone, text message, or email regarding this service request. Message and data rates may apply.</label>
        <label class="optional"><input type="checkbox" id="rwd-consent-marketing"> I would also like occasional service updates and helpful home-improvement information.</label>
      </div>
      <div class="rwd-full rwd-location-guide"><strong>Your choice matters</strong><span>Marketing consent is optional and is not selected automatically.</span></div>
      ${continueButton("rwd-consent-submit", "Review My Request")}
    `);
    $("rwd-consent-submit").addEventListener("click", async () => {
      const consent = { service: checked("rwd-consent-service"), marketing: checked("rwd-consent-marketing") };
      if (!consent.service) return inlineError("Please allow Revived to contact you about this service request.");
      appendMessage("user", "Contact consent confirmed");
      const result = await sendMessage({ consent });
      if (result) renderBotTurn(result);
    });
  }

  function renderReview(data) {
    const errors = data.validation_errors || [];
    const ready = errors.length === 0;
    const sections = [
      reviewSection("Contact Details", [
        ["Full name", data.full_name], ["Email", data.email, data.email_verified ? "Verified" : "Provided"],
        ["Phone", data.phone_display || data.phone, data.phone_verified ? "Verified" : "Provided"],
        ["Preferred contact", [data.contact_method, data.contact_day, data.contact_time, data.time_zone].filter(Boolean).join(" · ")],
      ]),
      reviewSection("Project Location", [
        ["City and state", [data.city, data.state].filter(Boolean).join(", "), data.address_validation_status || "Provided"],
      ]),
      reviewSection("Service Request", [
        ["Service", data.service_type], ["Category", data.service_category], ["Request type", data.request_type],
        ["Priority", data.priority], ["Timeline", data.timeline], ["Budget", data.budget_range],
      ]),
    ];
    if (data.user_question || data.uploaded_files?.length || data.submitted_links?.length) {
      const support = [];
      if (data.user_question) support.push(["Final note", data.user_question]);
      if (data.uploaded_files?.length) support.push(["Uploaded files", data.uploaded_files.map((file) => `${file.name} (${file.scan_status})`).join(" · ")]);
      if (data.submitted_links?.length) support.push(["Reference links", data.submitted_links.join(" · ")]);
      sections.push(reviewSection("Photos and Notes", support));
    }

    inputArea.innerHTML = `
      <div class="rwd-review-card">
        <div class="rwd-review-hero"><div class="rwd-review-hero-icon">${ICONS.check}</div><div><span class="rwd-review-eyebrow">Final review</span><h3>Revived Service Request</h3><p>Check the details before sending them to the team.</p></div></div>
        <div class="rwd-review-badges"><span class="rwd-review-badge primary">${escapeHtml(data.client_classification || "Service Request")}</span><span class="rwd-review-badge">${escapeHtml(data.service_area_status || "Location Review")}</span><span class="rwd-review-badge ${data.priority === "Urgent" ? "warning" : "success"}">${escapeHtml(data.priority || "Normal")} Priority</span></div>
        ${ready ? `<div class="rwd-review-alert success"><strong>Ready for submission</strong><span>Your required contact, location, project, and consent details are complete.</span></div>` : `<div class="rwd-review-alert warning"><strong>More information is required</strong><ul>${errors.map((error) => `<li>${escapeHtml(error)}</li>`).join("")}</ul></div>`}
        <div class="rwd-review-sections">${sections.join("")}</div>
        <div class="rwd-review-security-note"><span>${ICONS.check}</span><p>Your information and uploaded files are stored for project review. Files remain unavailable for automatic preview until security scanning is complete.</p></div>
        <div class="rwd-review-actions"><button class="rwd-primary-action" id="rwd-submit-review" ${ready ? "" : "disabled"}>${ready ? "Submit Service Request" : "Complete Required Details"}</button><button class="rwd-secondary-action" id="rwd-edit-callback">Edit Callback</button></div>
      </div>
    `;
    $("rwd-submit-review").addEventListener("click", async () => {
      if (!ready) return;
      const button = $("rwd-submit-review");
      button.disabled = true;
      button.textContent = "Submitting…";
      const result = await sendMessage({ input: "submit" });
      if (result) renderBotTurn(result);
    });
    $("rwd-edit-callback").addEventListener("click", async () => {
      appendMessage("user", "Edit callback preference");
      const result = await sendMessage({ input: "edit_callback" });
      if (result) renderBotTurn(result);
    });
  }

  function reviewSection(title, items) {
    const valid = items.filter(([, value]) => value !== undefined && value !== null && value !== "");
    if (!valid.length) return "";
    return `<section class="rwd-review-section"><div class="rwd-review-section-title"><span>${ICONS.info}</span><strong>${escapeHtml(title)}</strong></div><div class="rwd-review-list">${valid.map(([label, value, status]) => `<div class="rwd-review-item ${String(value).length > 60 ? "full" : ""}"><span class="rwd-review-label">${escapeHtml(label)}</span><div class="rwd-review-value"><strong>${escapeHtml(String(value))}</strong>${status ? `<span class="rwd-review-item-status">${escapeHtml(status)}</span>` : ""}</div></div>`).join("")}</div></section>`;
  }

  function renderTerminal(data) {
    const isContact = data.request_kind === "contact";
    inputArea.innerHTML = `
      <div class="rwd-form-card">
        <div class="rwd-confirmation-card rwd-full"><div class="rwd-confirmation-icon">${ICONS.check}</div><div><strong>${isContact ? "Message sent" : "Request submitted"}</strong><span>Reference: ${escapeHtml(data.reference_number || "Saved")}</span></div></div>
        ${isContact ? `
          <label class="rwd-full">Contact method<span>${escapeHtml(data.preferred_contact || "Provided contact method")}</span></label>
          <label class="rwd-full">Your message<span>${escapeHtml(data.message || "Message received")}</span></label>
        ` : `
          <label>Service<span>${escapeHtml(data.service || "Service Request")}</span></label>
          <label>Location<span>${escapeHtml(data.location || "Not provided")}</span></label>
          <label class="rwd-full">Preferred contact<span>${escapeHtml(data.preferred_contact || "No preference")}</span></label>
        `}
        <label class="rwd-full">Next step<span>${escapeHtml(data.notice || "The Revived team will review your request and contact you.")}</span></label>
      </div>
      <div class="rwd-terminal-actions"><button class="rwd-primary-action" id="rwd-terminal-new">Start New Chat</button><button class="rwd-secondary-action" id="rwd-terminal-close">Close Chat</button></div>
    `;
    $("rwd-terminal-new").addEventListener("click", () => { modal.hidden = false; });
    $("rwd-terminal-close").addEventListener("click", closeChat);
  }

  function renderTextInput(type) {
    const placeholder = {
      email: "name@example.com", phone: "(555) 555-5555", verification_code: "Six-digit code",
      text_optional: "Type a final question or leave blank"
    }[type] || "Type your answer";
    const inputType = type === "email" ? "email" : type === "phone" ? "tel" : "text";
    const verificationActions = type === "verification_code" ? `
      <div class="rwd-verification-actions">
        ${currentTurn?.can_resend ? '<button type="button" class="rwd-secondary-action" id="rwd-resend-code">Resend Code</button>' : ''}
        ${currentTurn?.allow_unverified ? '<button type="button" class="rwd-text-link" id="rwd-skip-verification">Continue Without Verification</button>' : ''}
      </div>` : "";
    inputArea.innerHTML = `<div class="rwd-composer">
      <button type="button" class="rwd-composer-tool" id="rwd-composer-voice" title="Voice input" aria-label="Voice input">${ICONS.mic}</button>
      <button type="button" class="rwd-composer-tool" id="rwd-composer-attach" title="Upload a file or add a link" aria-label="Upload a file or add a link">${ICONS.paperclip}</button>
      <input id="rwd-text-input" type="${inputType}" placeholder="${placeholder}" ${type === "verification_code" ? 'inputmode="numeric" maxlength="6"' : ""}>
      <button type="button" id="rwd-text-submit" aria-label="Send">${ICONS.send}</button>
    </div>${verificationActions}`;
    const input = $("rwd-text-input");
    const submit = async () => {
      const val = input.value.trim();
      if (type !== "text_optional" && !val) return;
      appendMessage("user", val || "No additional question");
      input.value = "";
      const result = await sendMessage({ input: val });
      if (result) renderBotTurn(result);
    };
    $("rwd-text-submit").addEventListener("click", submit);
    $("rwd-composer-voice").addEventListener("click", () => startVoiceInput(input));
    $("rwd-composer-attach").addEventListener("click", () => { attachmentPanel.hidden = !attachmentPanel.hidden; });
    input.addEventListener("keydown", (event) => { if (event.key === "Enter") submit(); });
    $("rwd-resend-code")?.addEventListener("click", async () => {
      appendMessage("user", "Resend verification code");
      const result = await sendMessage({ input: "resend_code" });
      if (result) renderBotTurn(result);
    });
    $("rwd-skip-verification")?.addEventListener("click", async () => {
      appendMessage("user", "Continue without verification");
      const result = await sendMessage({ input: "continue_unverified" });
      if (result) renderBotTurn(result);
    });
    setTimeout(() => input.focus(), 50);
  }

  async function uploadFile(file, category) {
    if (!file) return inlineError("Choose a file before uploading.");
    appendMessage("user", `Uploading ${file.name}`);
    const formData = new FormData();
    formData.append("session_id", sessionId);
    formData.append("file", file);
    formData.append("document_category", category || "Project Photo");
    try {
      const data = await apiFetch(`${API_BASE}/chat/upload`, { method: "POST", body: formData });
      appendMessage("bot", `${data.original_filename} was received. Security scan status: ${data.scan_status}.`);
      $("rwd-global-file").value = "";
    } catch (_) { /* rendered */ }
  }

  async function addLink(url) {
    if (!url) return inlineError("Enter a link first.");
    try {
      const data = await apiFetch(`${API_BASE}/chat/link`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sessionId, url })
      });
      appendMessage("bot", data.message);
    } catch (_) { /* rendered */ }
  }

  function handleAttachmentAction(event) {
    const action = event.target.closest("button")?.dataset.attachAction;
    if (!action) return;
    attachmentPanel.hidden = true;
    if (action === "file") { $("rwd-global-file").dataset.category = "Project Photo"; $("rwd-global-file").click(); }
    if (action === "link") {
      const panel = document.createElement("div");
      panel.className = "rwd-inline-link-panel";
      panel.innerHTML = `<input id="rwd-global-link" placeholder="https://example.com/reference"><button id="rwd-global-link-add">Add Link</button>`;
      inputArea.prepend(panel);
      $("rwd-global-link-add").addEventListener("click", async () => { await addLink(value("rwd-global-link")); panel.remove(); });
    }
  }

  function toggleSpeaker() {
    speakerEnabled = !speakerEnabled;
    storage.set(SPEAKER_KEY, speakerEnabled ? "1" : "0");
    if (!speakerEnabled) window.speechSynthesis?.cancel();
    updateSpeakerButton();
    if (speakerEnabled && currentTurn?.prompt) speakText(currentTurn.prompt);
  }

  function updateSpeakerButton() { $("rwd-speaker").classList.toggle("active", speakerEnabled); }
  function speakText(text) {
    if (!speakerEnabled || !("speechSynthesis" in window) || !text) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = "en-US";
    utterance.rate = 1;
    window.speechSynthesis.speak(utterance);
  }

  function startVoiceInput(input) {
    const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Recognition) return inlineError("Voice input is not supported by this browser.");
    speechRecognition?.abort?.();
    speechRecognition = new Recognition();
    speechRecognition.lang = "en-US";
    speechRecognition.interimResults = false;
    speechRecognition.onresult = (event) => { input.value = event.results[0][0].transcript; input.focus(); };
    speechRecognition.onerror = () => inlineError("Voice input could not be completed. Please type your answer.");
    speechRecognition.start();
  }

  function inlineError(message) { appendMessage("bot", message, "error"); }
  function formCard(content) { return `<div class="rwd-form-card">${content}</div>`; }
  function continueButton(id, label = "Continue") { return `<button type="button" class="rwd-primary-action rwd-full" id="${id}">${label}</button>`; }
  function value(id) { return ($(id)?.value || "").trim(); }
  function checked(id) { return Boolean($(id)?.checked); }
  function titleCase(value) { return String(value || "").replace(/_/g, " ").replace(/\b\w/g, (char) => char.toUpperCase()); }
  function escapeHtml(value) { return String(value ?? "").replace(/[&<>'"]/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"})[char]); }
  function escapeAttribute(value) { return escapeHtml(value); }
})();
