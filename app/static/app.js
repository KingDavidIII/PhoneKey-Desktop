"use strict";

const TOKEN_STORAGE_KEY = "phonekey.session-token";
const PROTOCOL_VERSION = 1;
const RECONNECT_MAX_DELAY_MS = 10_000;
const DEFAULT_CLIPBOARD_LIMIT_BYTES = 262_144;

let websocket = null;
let reconnectTimer = null;
let reconnectDelayMs = 750;
let requestId = 0;
let installPrompt = null;
let terminalAuthFailure = false;
let toastTimer = null;
let sessionReady = false;
let clipboardBusy = false;
let clipboardCapability = {
  enabled: false,
  maxBytes: DEFAULT_CLIPBOARD_LIMIT_BYTES,
};

const mods = { shift: false, ctrl: false, alt: false };
const dot = document.getElementById("dot");
const statusText = document.getElementById("stext");
const toast = document.getElementById("toast");
const textInput = document.getElementById("ti");
const clipboardModeButton = document.getElementById("clipboard-mode-button");
const clipboardText = document.getElementById("clipboard-text");
const clipboardCounter = document.getElementById("clipboard-counter");
const clipboardStatus = document.getElementById("clipboard-status");
const clipboardSendButton = document.getElementById("clipboard-send-button");
const clipboardGetButton = document.getElementById("clipboard-get-button");
const clipboardCopyButton = document.getElementById("clipboard-copy-button");
const clipboardClearButton = document.getElementById("clipboard-clear-button");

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
  updateClipboardControls();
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

function normaliseClipboardCapability(payload) {
  const enabled = payload?.enabled === true;
  const reportedLimit = Number(payload?.max_bytes);
  const maxBytes = Number.isSafeInteger(reportedLimit) && reportedLimit > 0
    ? reportedLimit
    : DEFAULT_CLIPBOARD_LIMIT_BYTES;

  return { enabled, maxBytes };
}

function updateClipboardCapability(payload) {
  clipboardCapability = normaliseClipboardCapability(payload);
  clipboardModeButton.disabled = !clipboardCapability.enabled;
  clipboardModeButton.setAttribute(
    "aria-disabled",
    String(!clipboardCapability.enabled),
  );

  if (!clipboardCapability.enabled && document.body.dataset.mode === "clipboard") {
    setMode("keyboard");
  }

  updateClipboardCounter();
  updateClipboardControls();
}

function connect() {
  if (!sessionToken) {
    terminalAuthFailure = true;
    sessionReady = false;
    setConnectionState("unauthorised", "Pairing link required");
    showToast("Open the complete pairing URL printed by the PC.", true);
    return;
  }

  if (websocket && [WebSocket.CONNECTING, WebSocket.OPEN].includes(websocket.readyState)) {
    return;
  }

  sessionReady = false;
  setConnectionState("offline", "Connecting...");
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
      sessionReady = true;
      updateClipboardCapability(payload.capabilities?.clipboard);
      setConnectionState("online", "Connected");
      return;
    }

    if (payload.type === "error") {
      showToast(payload.message || "The PC rejected that input.", true);
    }
  });

  websocket.addEventListener("close", (event) => {
    websocket = null;
    sessionReady = false;
    updateClipboardControls();

    if (event.code === 1008 || event.code === 4401) {
      terminalAuthFailure = true;
      setConnectionState("unauthorised", "Pairing expired");
      showToast("Restart PhoneKey and open its latest pairing link.", true);
      return;
    }

    setConnectionState("offline", "Reconnecting...");
    scheduleReconnect();
  });

  websocket.addEventListener("error", () => {
    if (websocket) websocket.close();
  });
}

function emit(command) {
  if (!websocket || websocket.readyState !== WebSocket.OPEN || !sessionReady) {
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

function setMode(name) {
  if (name === "clipboard" && !clipboardCapability.enabled) {
    showToast("Clipboard sharing is disabled on this PC.", true);
    return;
  }

  document.body.dataset.mode = name;
  document.querySelectorAll("[data-mode-target]").forEach((button) => {
    const active = button.dataset.modeTarget === name;
    button.classList.toggle("on", active);
    button.setAttribute("aria-pressed", String(active));
  });

  if (name === "clipboard") {
    clipboardText.focus({ preventScroll: true });
  }
}

function utf8Length(value) {
  return new TextEncoder().encode(value).length;
}

function formatBytes(bytes) {
  if (bytes < 1_024) return `${bytes} B`;
  if (bytes < 1_048_576) return `${(bytes / 1_024).toFixed(1)} KiB`;
  return `${(bytes / 1_048_576).toFixed(1)} MiB`;
}

function updateClipboardCounter() {
  const bytes = utf8Length(clipboardText.value);
  const overLimit = bytes > clipboardCapability.maxBytes;

  clipboardCounter.textContent = `${formatBytes(bytes)} / ${formatBytes(clipboardCapability.maxBytes)}`;
  clipboardCounter.classList.toggle("over", overLimit);
  clipboardText.setAttribute("aria-invalid", String(overLimit));
  updateClipboardControls();

  return { bytes, overLimit };
}

function setClipboardStatus(message, isError = false) {
  clipboardStatus.textContent = message;
  clipboardStatus.classList.toggle("error", isError);
}

function updateClipboardControls() {
  const connected = sessionReady && document.body.dataset.connection === "online";
  const textAvailable = clipboardText.value.length > 0;
  const overLimit = utf8Length(clipboardText.value) > clipboardCapability.maxBytes;

  clipboardSendButton.disabled = (
    clipboardBusy
    || !connected
    || !clipboardCapability.enabled
    || !textAvailable
    || overLimit
  );
  clipboardGetButton.disabled = (
    clipboardBusy
    || !connected
    || !clipboardCapability.enabled
  );
  clipboardCopyButton.disabled = clipboardBusy || !textAvailable;
  clipboardClearButton.disabled = clipboardBusy || !textAvailable;

  if (!clipboardCapability.enabled) {
    setClipboardStatus("Disabled by PC");
  } else if (!connected) {
    setClipboardStatus("Waiting for connection");
  } else if (overLimit) {
    setClipboardStatus("Text exceeds the PC limit", true);
  } else if (!clipboardBusy) {
    setClipboardStatus("Ready");
  }
}

function setClipboardBusy(value, message = "Working...") {
  clipboardBusy = value;
  if (value) setClipboardStatus(message);
  updateClipboardControls();
}

async function clipboardRequest(method, text = null) {
  if (!sessionToken) {
    throw new Error("A valid pairing token is required.");
  }

  const headers = {
    Accept: "application/json",
    Authorization: `Bearer ${sessionToken}`,
  };
  const options = {
    method,
    headers,
    cache: "no-store",
    credentials: "omit",
  };

  if (text !== null) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify({ text });
  }

  const response = await fetch("/api/clipboard", options);
  let payload = null;

  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (response.status === 401) {
    terminalAuthFailure = true;
    sessionReady = false;
    setConnectionState("unauthorised", "Pairing expired");
  }

  if (!response.ok) {
    throw new Error(
      payload?.error?.message || `Clipboard request failed (${response.status}).`,
    );
  }

  return payload;
}

async function getClipboardFromPc() {
  setClipboardBusy(true, "Reading from PC...");

  try {
    const payload = await clipboardRequest("GET");
    clipboardText.value = payload.text || "";
    updateClipboardCounter();
    setClipboardStatus("Loaded from PC");
    showToast("PC clipboard loaded.");
  } catch (error) {
    setClipboardStatus("Could not read from PC", true);
    showToast(error.message || "Could not read the PC clipboard.", true);
  } finally {
    clipboardBusy = false;
    updateClipboardControls();
  }
}

async function sendClipboardToPc() {
  const { overLimit } = updateClipboardCounter();
  const value = clipboardText.value;

  if (!value) {
    showToast("Enter or paste text first.", true);
    return;
  }

  if (overLimit) {
    showToast("The text exceeds the PC clipboard limit.", true);
    return;
  }

  setClipboardBusy(true, "Sending to PC...");

  try {
    const payload = await clipboardRequest("PUT", value);
    setClipboardStatus(`Sent ${formatBytes(payload.utf8_bytes || 0)} to PC`);
    showToast("Text copied to the PC clipboard.");
  } catch (error) {
    setClipboardStatus("Could not send to PC", true);
    showToast(error.message || "Could not update the PC clipboard.", true);
  } finally {
    clipboardBusy = false;
    updateClipboardControls();
  }
}

async function copyClipboardOnPhone() {
  const value = clipboardText.value;

  if (!value) {
    showToast("There is no text to copy.", true);
    return;
  }

  try {
    if (navigator.clipboard?.writeText && window.isSecureContext) {
      await navigator.clipboard.writeText(value);
    } else {
      clipboardText.focus();
      clipboardText.select();
      clipboardText.setSelectionRange(0, value.length);

      if (!document.execCommand("copy")) {
        throw new Error("Copy was not accepted by this browser.");
      }
    }

    setClipboardStatus("Copied on phone");
    showToast("Text copied on this phone.");
  } catch {
    clipboardText.focus();
    clipboardText.select();
    setClipboardStatus("Select and copy manually", true);
    showToast("Your browser blocked automatic copy. The text is selected.", true);
  }
}

function clearClipboardEditor() {
  clipboardText.value = "";
  updateClipboardCounter();
  clipboardText.focus();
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
  const modeTarget = event.target.closest("[data-mode-target]");
  if (modeTarget) {
    setMode(modeTarget.dataset.modeTarget);
    return;
  }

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

clipboardText.addEventListener("input", updateClipboardCounter);
clipboardSendButton.addEventListener("click", sendClipboardToPc);
clipboardGetButton.addEventListener("click", getClipboardFromPc);
clipboardCopyButton.addEventListener("click", copyClipboardOnPhone);
clipboardClearButton.addEventListener("click", clearClipboardEditor);

document.querySelectorAll(".k,.qbtn,.tab,.sbtn,.modebtn,.clipbtn").forEach((element) => {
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

updateClipboardCapability(null);
updateClipboardCounter();
connect();
