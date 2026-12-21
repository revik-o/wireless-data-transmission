const { invoke } = window.__TAURI__.core;
const { getCurrentWindow } = window.__TAURI__.window;
const { listen } = window.__TAURI__.event;
const currentWindow = getCurrentWindow();

const buttonDefinitions = {
  minimize: { label: "Minimize", glyph: "–" },
  maximize: { label: "Maximize", glyph: "□" },
  close: { label: "Close", glyph: "✕" },
};

const stateLine = document.getElementById("state-line");
const layoutLine = document.getElementById("layout-line");
const titleText = document.getElementById("title-text");
const titleBar = document.getElementById("title-bar");

function record(kind, detail) {
  return invoke("record_measurement", { kind, detail: detail || {} }).catch(() => {});
}

function createButton(name) {
  const definition = buttonDefinitions[name];
  const button = document.createElement("button");
  button.type = "button";
  button.className = "window-button";
  button.dataset.button = name;
  button.setAttribute("aria-label", definition.label);
  button.textContent = definition.glyph;
  button.addEventListener("click", () => handleButton(name));
  return button;
}

async function handleButton(name) {
  await record("button-click", { button: name });
  if (name === "minimize") await currentWindow.minimize();
  if (name === "maximize") await currentWindow.toggleMaximize();
  if (name === "close") await currentWindow.close();
}

function renderLayout(resolved) {
  const leading = document.getElementById("leading-buttons");
  const trailing = document.getElementById("trailing-buttons");
  leading.replaceChildren(...resolved.layout.leading.map(createButton));
  trailing.replaceChildren(...resolved.layout.trailing.map(createButton));
  layoutLine.textContent = "layout " + JSON.stringify(resolved);
  reportMaximizeButtonRectangle();
  refreshState("layout");
}

async function loadLayout(reason) {
  const resolved = await invoke("read_button_layout");
  const doubleClickAction = await invoke("read_double_click_action");
  renderLayout(resolved);
  await record("layout", { reason, resolved, doubleClickAction });
}

async function refreshState(reason) {
  const isMaximized = await currentWindow.isMaximized();
  const size = await currentWindow.innerSize();
  const scaleFactor = await currentWindow.scaleFactor();
  document.body.classList.toggle("is-maximized", isMaximized);
  const maximizeButton = document.querySelector('[data-button="maximize"]');
  if (maximizeButton) {
    maximizeButton.textContent = isMaximized ? "❐" : "□";
    maximizeButton.setAttribute("aria-label", isMaximized ? "Restore" : "Maximize");
  }
  stateLine.textContent = "maximized=" + isMaximized + " size=" + size.width + "x" + size.height + " scale=" + scaleFactor;
  const maximizeLabel = maximizeButton ? maximizeButton.getAttribute("aria-label") : null;
  await record("state", { reason, isMaximized, width: size.width, height: size.height, scaleFactor, maximizeLabel });
  reportMaximizeButtonRectangle();
}

function reportMaximizeButtonRectangle() {
  const maximizeButton = document.querySelector('[data-button="maximize"]');
  const box = maximizeButton ? maximizeButton.getBoundingClientRect() : null;
  const rectangle = box ? { left: box.left, top: box.top, width: box.width, height: box.height } : null;
  invoke("report_maximize_button_rectangle", { rectangle }).catch(() => {});
}

async function handleDoubleClick() {
  const action = await invoke("handle_title_bar_double_click");
  await record("double-click", { action });
}

const dragThresholdPixels = 4;
let pendingDrag = null;

titleText.addEventListener("mousedown", async (event) => {
  await record("title-mousedown", { button: event.button, detail: event.detail });
  if (event.button !== 0) return;
  if (event.detail === 2) {
    pendingDrag = null;
    await handleDoubleClick();
    return;
  }
  if (event.detail === 1) pendingDrag = { screenX: event.screenX, screenY: event.screenY };
});

document.addEventListener("mouseup", () => {
  pendingDrag = null;
});

document.addEventListener("mousemove", async (event) => {
  if (!pendingDrag || (event.buttons & 1) === 0) return;
  const distance = Math.hypot(event.screenX - pendingDrag.screenX, event.screenY - pendingDrag.screenY);
  if (distance < dragThresholdPixels) return;
  pendingDrag = null;
  await record("drag-requested", { screenX: event.screenX, screenY: event.screenY });
  try {
    await currentWindow.startDragging();
    await record("drag-call-returned", {});
  } catch (failure) {
    await record("drag-call-failed", { message: String(failure) });
  }
});

titleBar.addEventListener("contextmenu", async (event) => {
  event.preventDefault();
  try {
    const shown = await invoke("show_window_menu");
    await record("window-menu", { shown });
  } catch (failure) {
    await record("window-menu-failed", { message: String(failure) });
  }
});

document.addEventListener("keydown", async (event) => {
  if (!event.altKey || event.code !== "Space") return;
  event.preventDefault();
  try {
    const shown = await invoke("show_window_menu", { placement: "windowOrigin" });
    await record("window-menu", { shown, trigger: "alt-space" });
  } catch (failure) {
    await record("window-menu-failed", { message: String(failure) });
  }
});

for (const handle of document.querySelectorAll(".resize-handle")) {
  handle.addEventListener("mousedown", async (event) => {
    if (event.button !== 0) return;
    const direction = handle.dataset.direction;
    await record("resize-requested", { direction });
    try {
      await currentWindow.startResizeDragging(direction);
    } catch (failure) {
      await record("resize-call-failed", { direction, message: String(failure) });
    }
  });
}

let lastPointerRecord = 0;
document.addEventListener("pointermove", (event) => {
  const now = performance.now();
  if (now - lastPointerRecord < 150) return;
  lastPointerRecord = now;
  record("pointer", { clientX: event.clientX, clientY: event.clientY, screenX: event.screenX, screenY: event.screenY });
});

currentWindow.onResized(() => refreshState("resized"));
currentWindow.onMoved(() => record("moved", {}));
currentWindow.onFocusChanged((event) => record("focus", { focused: event.payload }));
currentWindow.onScaleChanged(() => refreshState("scale-changed"));
listen("chrome://button-layout-changed", (event) => loadLayout("setting-changed:" + event.payload));
listen("chrome://maximize-button-hover-changed", (event) => {
  const maximizeButton = document.querySelector('[data-button="maximize"]');
  if (maximizeButton) maximizeButton.classList.toggle("is-hovered", event.payload === true);
  record("overlay-hover", { hovered: event.payload });
});
window.addEventListener("resize", reportMaximizeButtonRectangle);

loadLayout("startup");
