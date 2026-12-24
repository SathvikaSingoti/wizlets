const find = (id) => document.getElementById(id);
const wizard = makeWizard("asleep", false);
find("stage").append(wizard);
letItSnow(24);

let socket;
let worker;
let awake = false; // Python has finished loading
let pieces = 0;
let retryIn = 1000;

function show(mood, status, note = "") {
  wizard.dataset.mood = mood;
  find("status").textContent = status;
  find("note").textContent = note;
}

function send(message) {
  if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify(message));
}

function rest() {
  if (awake) show("awake", "Wand at the ready", "Keep this page open and your screen on.");
  else show("asleep", "Warming up your wand", "Python is loading. The first time takes a few seconds.");
}

function broken(error) {
  console.error(error);
  show("gone", "Python couldn't start here", "Refresh to try again, or update your browser if it keeps happening.");
}

function startWorker() {
  worker = new Worker("/static/worker.js", { type: "module" });
  worker.onerror = (error) => broken(error.message);
  worker.onmessage = ({ data }) => {
    if (data.type === "ready") {
      awake = true;
      send(data);
      if (socket.readyState === WebSocket.OPEN) rest();
    } else if (data.type === "broken") {
      broken(data.error);
    } else {
      send(data);
      if (data.type === "result") {
        pieces += 1;
        find("count").textContent = pieces;
        find("count").hidden = false;
        show("happy", pieces === 1 ? "piece cast" : "pieces cast", "Keep this page open and your screen on.");
      }
    }
  };
}

const onMessage = {
  welcome({ name, colour }) {
    find("name").textContent = name;
    document.documentElement.style.setProperty("--colour", colour);
    wizard.classList.toggle("bearded", hasBeard(name));
    document.querySelector("meta[name=theme-color]").content = colour;
    rest();
    if (awake) send({ type: "ready" });
  },
  job(message) {
    pieces = 0;
    find("count").hidden = true;
    worker.postMessage(message);
  },
  piece(message) {
    worker.postMessage(message);
    // Stay happy for a beat before looking busy again, so progress is visible.
    setTimeout(() => {
      if (wizard.dataset.mood !== "gone") wizard.dataset.mood = "busy";
    }, 250);
    if (!pieces) show("busy", "Casting your first piece", "Keep this page open and your screen on.");
  },
  finish() {
    if (pieces) show("happy", pieces === 1 ? "piece cast. Well done, wizlet!" : "pieces cast. Well done, wizlet!", "Stay for the next spell.");
    else rest();
  },
};

function connect() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  socket = new WebSocket(`${scheme}://${location.host}${location.pathname}/ws`);
  socket.onopen = () => (retryIn = 1000);
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    onMessage[message.type](message);
  };
  socket.onclose = () => {
    show("gone", "Lost the others", "Trying to get back in. Check that you're on the same Wi-Fi.");
    setTimeout(connect, retryIn);
    retryIn = Math.min(retryIn * 2, 10000);
  };
}

// Phones only allow this on https pages. Everywhere else we ask nicely instead.
async function stayOn() {
  if (document.visibilityState !== "visible") return;
  try {
    await navigator.wakeLock?.request("screen");
  } catch {
    // Low battery or not allowed. The note on screen covers it.
  }
}
document.addEventListener("visibilitychange", stayOn);

stayOn();
startWorker();
connect();
