const find = (id) => document.getElementById(id);
const wizard = makeWizard("asleep", false);
wizard.removeAttribute("aria-hidden");
wizard.setAttribute("role", "img");
wizard.setAttribute("aria-label", "A little wizard wearing a pointed hat with a star");
find("stage").append(wizard);
letItSnow(24);

let socket;
let worker;
let awake = false; // Python has finished loading
let pieces = 0;
let lastAnnouncementTime = 0;
let retryIn = 1000;

// The party gives each wizard a token, and sending it back gets you the same wizard.
// localStorage keeps it when the page is closed. Tabs share that one, so each tab also
// keeps its own in sessionStorage. Both can be blocked, and then we only have this copy.
const REPLACED = 4001; // close code: another page took over this wizard
let token = recall("sessionStorage");

function recall(storage) {
  try {
    return window[storage].getItem("wizlet-token");
  } catch {
    return null;
  }
}

function remember(storage) {
  try {
    window[storage].setItem("wizlet-token", token);
  } catch {
    // Blocked or full. We still have the copy above until the page reloads.
  }
}

function updateCount(finished = false) {
  find("count").textContent = pieces;
  find("count").hidden = !pieces;

  const label = pieces === 1 ? "piece cast" : "pieces cast";
  find("piece-label").textContent = pieces ? label + (finished ? ". " : "") : "";
}

function show(mood, status, note = "") {
  wizard.dataset.mood = mood;

  if (find("status").textContent !== status) {
    find("status").textContent = status;
  }

  if (find("note").textContent !== note) {
    find("note").textContent = note;
  }
}

// When the wizard is clicked (awake/happy) we add the animation.the animation class is removed  when it ends.
wizard.addEventListener("click", () => {
  const mood = wizard.dataset.mood;
  if (mood === "awake" || mood === "happy") wizard.classList.add("tapped");
});
wizard.addEventListener("animationend", () => wizard.classList.remove("tapped"));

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
        const currentTime = Date.now();
        if (currentTime - lastAnnouncementTime >= 5000) {
          lastAnnouncementTime = currentTime;
          find("progress").textContent = pieces === 1 ? `${pieces} piece cast` : `${pieces} pieces cast`;
        }
        updateCount();
        show("happy", "", "Keep this page open and your screen on.");
      }
    }
  };
}

const onMessage = {
  welcome({ name, colour, token: mine }) {
    token = mine;
    remember("sessionStorage");
    remember("localStorage");
    find("name").textContent = name;
    document.documentElement.style.setProperty("--colour", colour);
    wizard.classList.toggle("bearded", hasBeard(name));
    document.querySelector("meta[name=theme-color]").content = colour;
    rest();
    if (awake) send({ type: "ready" });
  },
  job(message) {
    pieces = message.pieces ?? 0;
    find("count").textContent = pieces;
    find("count").hidden = !pieces;
    const title = String(message.title ?? "").trim();
    find("job-title").textContent = title;
    find("job-title").hidden = !title;
    lastAnnouncementTime = Date.now();
    find("progress").textContent = "";
    updateCount();
    if (pieces) show("happy", "", "Keep this page open and your screen on.");
    worker.postMessage(message);
  },
  piece(message) {
    //Wizard animation is stopped when a piece is cast. 
    wizard.classList.remove("tapped");
    worker.postMessage(message);
    // Stay happy for a beat before looking busy again, so progress is visible.
    setTimeout(() => {
      if (wizard.dataset.mood !== "gone") wizard.dataset.mood = "busy";
    }, 250);
    if (!pieces) show("busy", "Casting your first piece", "Keep this page open and your screen on.");
  },
  finish() {
      find("job-title").hidden = true;
      find("job-title").textContent = "";
      if (pieces) {
        const message = pieces === 1 ? "1 piece cast" : `${pieces} pieces cast`;
        if (find("progress").textContent !== message) {
          find("progress").textContent = message;
        }
        updateCount(true);
        const headline = pieces === 1 ? "piece cast. Well done, wizlet!" : "pieces cast. Well done, wizlet!";
        show("happy", headline, "Stay for the next spell.");
      } else {
        rest();
      }

  },
};

function connect() {
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const who = new URLSearchParams(token ? { token, mine: 1 } : { token: recall("localStorage") ?? "" });
  socket = new WebSocket(`${scheme}://${location.host}${location.pathname}/ws?${who}`);
  socket.onopen = () => (retryIn = 1000);
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    onMessage[message.type](message);
  };
  socket.onclose = ({ code }) => {
    if (code === REPLACED) token = null; // join as someone new, or we'd keep taking it from each other
    find("piece-label").textContent = "";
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
