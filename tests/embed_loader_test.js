"use strict";

const fs = require("fs");
const vm = require("vm");

const listeners = {};
const appended = [];
const iframe = {
  style: {},
  dataset: {},
  contentWindow: { postMessage() {} },
  setAttribute() {},
  addEventListener(type, handler) { this[`on_${type}`] = handler; }
};

const script = {
  src: "http://127.0.0.1:5000/static/js/embed.js",
  dataset: {}
};

const context = {
  console,
  URL,
  document: {
    currentScript: script,
    createElement(tag) {
      if (tag !== "iframe") throw new Error(`Unexpected element: ${tag}`);
      return iframe;
    },
    body: { appendChild(node) { appended.push(node); } },
    documentElement: { appendChild(node) { appended.push(node); } }
  },
  window: {
    location: { href: "http://127.0.0.1:5000/demo" },
    innerWidth: 1366,
    innerHeight: 900,
    matchMedia() { return { matches: false }; },
    addEventListener(type, handler) { listeners[type] = handler; }
  }
};
context.window.window = context.window;

vm.createContext(context);
vm.runInContext(fs.readFileSync("app/static/js/embed.js", "utf8"), context);

if (appended.length !== 1) throw new Error("Embed loader did not append exactly one iframe.");
if (iframe.src !== "http://127.0.0.1:5000/widget?embed=1&teaser_delay=650&teaser_minutes=15") throw new Error(`Unexpected widget URL: ${iframe.src}`);
if (iframe.style.width !== "124px" || iframe.style.height !== "124px") throw new Error("Closed iframe size is incorrect.");

listeners.message({
  origin: "http://127.0.0.1:5000",
  source: iframe.contentWindow,
  data: { type: "revived-chat-frame", open: true }
});
if (iframe.style.width !== "460px" || iframe.style.height !== "720px") throw new Error("Open desktop iframe size is incorrect.");

listeners.message({
  origin: "http://127.0.0.1:5000",
  source: iframe.contentWindow,
  data: { type: "revived-chat-frame", open: false }
});
if (iframe.style.width !== "124px" || iframe.style.height !== "124px") throw new Error("Close resize did not restore launcher size.");

listeners.message({
  origin: "http://127.0.0.1:5000",
  source: iframe.contentWindow,
  data: { type: "revived-chat-frame", open: false, teaser: true }
});
if (iframe.style.width !== "410px" || iframe.style.height !== "118px") throw new Error("Teaser iframe size is incorrect.");

console.log("Embed loader resize and teaser configuration test passed.");
