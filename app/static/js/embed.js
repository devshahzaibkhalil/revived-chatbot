(function () {
  "use strict";

  if (window.__REVIVED_CHATBOT_EMBEDDED__) return;
  window.__REVIVED_CHATBOT_EMBEDDED__ = true;

  const script = document.currentScript;
  if (!script || !script.src) {
    console.error("Revived chatbot: embed script URL could not be detected.");
    return;
  }

  const scriptUrl = new URL(script.src, window.location.href);
  const chatbotOrigin = scriptUrl.origin;
  const position = (script.dataset.position || "right").toLowerCase() === "left" ? "left" : "right";
  const desktopWidth = Math.min(460, Math.max(360, Number(script.dataset.width || 460)));
  const desktopHeight = Math.min(720, Math.max(520, Number(script.dataset.height || 720)));
  const edge = Math.max(0, Number(script.dataset.edge || 12));
  const bottom = Math.max(0, Number(script.dataset.bottom || 12));
  const teaserDelayMs = Math.min(60000, Math.max(0, Number(script.dataset.teaserDelay || 650)));
  const hasTeaserSeconds = script.dataset.teaserSeconds !== undefined;
  const hasTeaserMinutes = script.dataset.teaserMinutes !== undefined;
  const teaserSeconds = hasTeaserSeconds
    ? Math.min(3600, Math.max(3, Number(script.dataset.teaserSeconds)))
    : (!hasTeaserMinutes ? 15 : null); // default: 15-second popup unless minutes explicitly set
  const teaserMinutes = hasTeaserMinutes
    ? Math.min(60, Math.max(1, Number(script.dataset.teaserMinutes)))
    : null;

  const iframe = document.createElement("iframe");
  iframe.id = "revived-chatbot-frame";
  iframe.title = "Revived Windows and Doors Service Assistant";
  const widgetUrl = new URL(`${chatbotOrigin}/widget`);
  widgetUrl.searchParams.set("embed", "1");
  widgetUrl.searchParams.set("teaser_delay", String(teaserDelayMs));
  if (teaserSeconds !== null) {
    widgetUrl.searchParams.set("teaser_seconds", String(teaserSeconds));
  }
  if (teaserMinutes !== null) {
    widgetUrl.searchParams.set("teaser_minutes", String(teaserMinutes));
  }
  iframe.src = widgetUrl.toString();
  iframe.allow = "microphone";
  iframe.setAttribute("scrolling", "no");
  iframe.setAttribute("aria-label", "Revived Windows and Doors Service Assistant");
  iframe.style.position = "fixed";
  iframe.style.zIndex = "2147483000";
  iframe.style.border = "0";
  iframe.style.background = "transparent";
  iframe.style.overflow = "hidden";
  iframe.style.colorScheme = "normal";
  iframe.style.transition = "width 160ms ease, height 160ms ease, inset 160ms ease";
  iframe.style.bottom = `${bottom}px`;
  iframe.style[position] = `${edge}px`;
  iframe.style.maxWidth = "100vw";
  iframe.style.maxHeight = "100dvh";

  let isOpen = false;
  let teaserVisible = false;

  function isMobile() {
    return window.matchMedia("(max-width: 560px)").matches;
  }

  function applySize(open, teaser = teaserVisible) {
    isOpen = Boolean(open);
    teaserVisible = Boolean(teaser) && !isOpen;
    if (isOpen) {
      if (isMobile()) {
        iframe.style.width = "100vw";
        iframe.style.height = "100dvh";
        iframe.style.left = "0";
        iframe.style.right = "0";
        iframe.style.bottom = "0";
      } else {
        iframe.style.width = `${Math.min(desktopWidth, window.innerWidth)}px`;
        iframe.style.height = `${Math.min(desktopHeight, window.innerHeight)}px`;
        iframe.style.bottom = `${bottom}px`;
        iframe.style[position] = `${edge}px`;
        iframe.style[position === "right" ? "left" : "right"] = "auto";
      }
    } else if (teaserVisible) {
      iframe.style.width = `${Math.min(410, window.innerWidth)}px`;
      iframe.style.height = "118px";
      iframe.style.bottom = `${bottom}px`;
      iframe.style[position] = `${edge}px`;
      iframe.style[position === "right" ? "left" : "right"] = "auto";
    } else {
      iframe.style.width = "124px";
      iframe.style.height = "124px";
      iframe.style.bottom = `${bottom}px`;
      iframe.style[position] = `${edge}px`;
      iframe.style[position === "right" ? "left" : "right"] = "auto";
    }
  }

  function acknowledge() {
    try {
      iframe.contentWindow.postMessage({ type: "revived-parent-ready" }, chatbotOrigin);
    } catch (_) {
      // The next widget-ready message will retry the handshake.
    }
  }

  window.addEventListener("message", function (event) {
    if (event.origin !== chatbotOrigin || event.source !== iframe.contentWindow) return;
    const data = event.data || {};

    if (data.type === "revived-widget-ready") {
      acknowledge();
      applySize(Boolean(data.open), Boolean(data.teaser));
      return;
    }

    if (data.type === "revived-chat-frame") {
      applySize(Boolean(data.open), Boolean(data.teaser));
      try {
        iframe.contentWindow.postMessage(
          { type: "revived-parent-resize-complete", open: Boolean(data.open) },
          chatbotOrigin
        );
      } catch (_) {}
    }
  });

  window.addEventListener("resize", function () {
    applySize(isOpen, teaserVisible);
  });

  iframe.addEventListener("load", function () {
    acknowledge();
  });

  applySize(false, false);
  (document.body || document.documentElement).appendChild(iframe);
})();
