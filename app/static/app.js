"use strict";

const TOKEN_STORAGE_KEY = "phonekey.session-token";
const PROTOCOL_VERSION = 1;
const RECONNECT_MAX_DELAY_MS = 10_000;

let websocket = null;
let reconnectTimer = null;
let reconnectDelayMs = 750;
let requestId = 0;
let installPrompt = null;
let terminalAuthFailure = false;
let toastTimer = null;

const mods = { shift: false, ctrl: false, alt: false };
const dot = document.getElementById("dot");
const statusText = document.getElementById("stext");
const toast = document.getElementById("toast");
const textInput = document.getElementById("ti");

function resolveSessionToken() {
  const url = new URL(window.location.href);
  const tokenFromUrl = url.searchParams.get("token");

  if (tokenFromUrl) {
    localStorage.setItem(TOKEN_STORAGE_KEY, tokenFromUrl);
    url.searchParams.delete("token");
    history.replaceState(null, "", `${url.pathname}${url.search}${url.hash}`);
    return tokenFromUrl;
  }

  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

const sessionToken = resolveSessionToken();

function showToast(message, isError = false) {
  if (!toast) return;

  window.clearTimeout(toastTimer);
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  toastTimer = window.setTimeout(() => toast.classList.remove("show"), 2_800);
}

function setConnectionState(state, label) {
  document.body.dataset.connection = state;
  dot.classList.toggle("on", state === "online");
  statusText.textContent = label;
}

function websocketUrl() {
  const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${scheme}//${window.location.host}/ws?token=${encodeURIComponent(sessionToken)}`;
}

function scheduleReconnect() {
  if (terminalAuthFailure || reconnectTimer !== null) return;

  const jitter = Math.floor(Math.random() * 250);
  reconnectTimer = window.setTimeout(() => {
    reconnectTimer = null;
    connect();
  }, reconnectDelayMs + jitter);

  reconnectDelayMs = Math.min(reconnectDelayMs * 1.8, RECONNECT_MAX_DELAY_MS);
}

function connect() {
  if (!sessionToken) {
    terminalAuthFailure = true;
    setConnectionState("unauthorised", "Pairing link required");
    showToast("Open the complete pairing URL printed by the PC.", true);
    return;
  }

  if (websocket && [WebSocket.CONNECTING, WebSocket.OPEN].includes(websocket.readyState)) {
    return;
  }

  setConnectionState("offline", "Connecting…");
  websocket = new WebSocket(websocketUrl());

  websocket.addEventListener("open", () => {
    reconnectDelayMs = 750;
    setConnectionState("online", "Connected");
  });

  websocket.addEventListener("message", (event) => {
    let payload;
    try {
      payload = JSON.parse(event.data);
    } catch {
      return;
    }

    if (payload.type === "session.ready") {
      setConnectionState("online", "Connected");
      return;
    }

    if (payload.type === "error") {
      showToast(payload.message || "The PC rejected that input.", true);
    }
  });

  websocket.addEventListener("close", (event) => {
    websocket = null;

    if (event.code === 1008 || event.code === 4401) {
      terminalAuthFailure = true;
      setConnectionState("unauthorised", "Pairing expired");
      showToast("Restart PhoneKey and open its latest pairing link.", true);
      return;
    }

    setConnectionState("offline", "Reconnecting…");
    scheduleReconnect();
  });

  websocket.addEventListener("error", () => {
    if (websocket) websocket.close();
  });
}

function emit(command) {
  if (!websocket || websocket.readyState !== WebSocket.OPEN) {
    showToast("PhoneKey is not connected to the PC.", true);
    return false;
  }

  requestId += 1;
  websocket.send(JSON.stringify({
    version: PROTOCOL_VERSION,
    type: "keyboard.input",
    request_id: requestId,
    ...command,
  }));
  return true;
}

function activeMods() {
  return Object.keys(mods).filter((modifier) => mods[modifier]);
}

function toggleMod(modifier) {
  if (!(modifier in mods)) return;

  mods[modifier] = !mods[modifier];
  const element = document.getElementById(`m-${modifier}`);
  if (element) element.classList.toggle("on", mods[modifier]);
}

function resetModifiers() {
  Object.keys(mods).forEach((modifier) => {
    if (mods[modifier]) toggleMod(modifier);
  });
}

function tcx(element) {
  let character = element.dataset.ch;
  if (!character) return;

  if (mods.shift && /^[a-z]$/i.test(character)) {
    character = character.toUpperCase();
  }

  const modifiers = activeMods().filter((modifier) => modifier !== "shift");
  if (emit({ action: "type", key: character, modifiers }) && mods.shift) {
    toggleMod("shift");
  }
}

function sk(name) {
  if (emit({ action: "key", key: name, modifiers: activeMods() })) {
    resetModifiers();
  }
}

function combo(key, ...modifiers) {
  emit({ action: "key", key, modifiers });
}

function sendText() {
  const value = textInput.value;
  if (!value) return;

  if (emit({ action: "type", key: value, modifiers: [] })) {
    textInput.value = "";
  }
}

function setLayer(name) {
  ["alpha", "num", "sym", "fn"].forEach((layer) => {
    document.getElementById(`l-${layer}`).classList.toggle("on", layer === name);
    document.getElementById(`t-${layer}`).classList.toggle("on", layer === name);
  });
}

function dispatchAction(element) {
  const action = element.dataset.action;

  switch (action) {
    case "character":
      tcx(element);
      break;
    case "modifier":
      toggleMod(element.dataset.modifier);
      break;
    case "key":
      sk(element.dataset.key);
      break;
    case "combo":
      combo(
        element.dataset.key,
        ...(element.dataset.modifiers || "").split(",").filter(Boolean),
      );
      break;
    case "send":
      sendText();
      break;
    case "layer":
      setLayer(element.dataset.layer);
      break;
    default:
      break;
  }
}

document.addEventListener("click", (event) => {
  const target = event.target.closest("[data-action]");
  if (target) dispatchAction(target);
});

document.querySelectorAll(".k,.tab").forEach((element) => {
  element.setAttribute("role", "button");
  element.tabIndex = 0;
  element.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      dispatchAction(element);
    }
  });
});

textInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    sendText();
  }
});

document.querySelectorAll(".k,.qbtn,.tab,.sbtn").forEach((element) => {
  element.addEventListener(
    "touchstart",
    () => {
      if (navigator.vibrate) navigator.vibrate(6);
    },
    { passive: true },
  );
});

window.addEventListener("online", connect);
window.addEventListener("pagehide", () => websocket?.close(1000, "Page closed"));
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && !terminalAuthFailure) connect();
});

if ("serviceWorker" in navigator && (window.isSecureContext || window.location.hostname === "localhost")) {
  navigator.serviceWorker.register("/service-worker.js").catch(() => {});
}

window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  installPrompt = event;
  if (!localStorage.getItem("phonekey.install-dismissed")) {
    document.getElementById("install-banner").classList.add("show");
  }
});

document.getElementById("install-btn").addEventListener("click", async () => {
  if (!installPrompt) return;
  installPrompt.prompt();
  await installPrompt.userChoice;
  installPrompt = null;
  document.getElementById("install-banner").classList.remove("show");
});

document.getElementById("dismiss-btn").addEventListener("click", () => {
  document.getElementById("install-banner").classList.remove("show");
  localStorage.setItem("phonekey.install-dismissed", "1");
});

connect();
