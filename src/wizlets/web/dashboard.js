const find = (id) => document.getElementById(id);
const canvas = find("view");
const pen = canvas.getContext("2d");
const savePicture = find("save-picture");
const EMPTY = "#222d66";

const wizlets = new Map(); // id -> { name, colour, pieces, item, wizard, badge }
let job = null;
let view = null;
let done = 0;
let startedAt = null;
let waiting = "Waiting for a spell";

// ---- sounds: soft bell-like bleeps from WebAudio, no audio files. ----
// Off by default; the button remembers the presenter's choice.
const soundButton = find("sound");
let audio = null;
let soundOn = localStorage.getItem("wizlets-sound") === "on";
let lastTick = 0;

function showSound() {
  soundButton.textContent = soundOn ? "🔊 Sound on" : "🔇 Sound off";
  soundButton.setAttribute("aria-pressed", String(soundOn));
}

function wakeAudio() {
  if (!soundOn) return;
  audio = audio || new (window.AudioContext || window.webkitAudioContext)();
  audio.resume();
}

// One bell note: a sine with a quieter, faster-fading overtone.
function bell(freq, at, length = 0.5, volume = 0.07) {
  for (const [multiple, level] of [[1, 1], [2.76, 0.25]]) {
    const osc = audio.createOscillator();
    const gain = audio.createGain();
    osc.frequency.value = freq * multiple;
    gain.gain.setValueAtTime(volume * level, at);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
    osc.connect(gain).connect(audio.destination);
    osc.start(at);
    osc.stop(at + length);
  }
}

const sounds = {
  join() { // a little chime as a phone arrives
    if (!audio || !soundOn) return;
    bell(880, audio.currentTime);
    bell(1318, audio.currentTime + 0.09);
  },
  piece(doneCount, total) { // a tick per piece, capped so a flood stays gentle
    if (!audio || !soundOn) return;
    const now = performance.now();
    if (now - lastTick < 120) return;
    lastTick = now;
    const share = total ? doneCount / total : 0;
    bell(660 + 660 * share, audio.currentTime, 0.25, 0.035);
  },
  finish() { // a small fanfare
    if (!audio || !soundOn) return;
    [784, 988, 1175, 1568].forEach((freq, i) =>
      bell(freq, audio.currentTime + i * 0.12, 0.7, 0.08));
  },
};

soundButton.addEventListener("click", () => {
  soundOn = !soundOn;
  localStorage.setItem("wizlets-sound", soundOn ? "on" : "off");
  showSound();
  wakeAudio();
  sounds.join(); // confirm it works, straight away
});
// Browsers only start audio after a gesture, even when sound was left on.
document.addEventListener("pointerdown", wakeAudio, { once: true });
showSound();

// ---- views: how a job is drawn. Each one has started(), finished() and returned(). ----

// Cells laid out in a grid, coloured by whoever did them. Works for any job.
class GridView {
  constructor({ total }) {
    const box = find("stage").getBoundingClientRect();
    this.columns = Math.ceil(Math.sqrt((total * box.width) / box.height));
    this.rows = Math.ceil(total / this.columns);
    this.size = Math.max(6, Math.floor(1400 / this.columns));
    canvas.width = this.columns * this.size;
    canvas.height = this.rows * this.size;
    for (let piece = 0; piece < total; piece++) this.returned(piece);
  }
  cell(piece, colour, inset) {
    const x = (piece % this.columns) * this.size;
    const y = Math.floor(piece / this.columns) * this.size;
    const gap = this.size * inset;
    pen.clearRect(x, y, this.size, this.size);
    pen.fillStyle = colour;
    pen.beginPath();
    pen.roundRect(x + gap, y + gap, this.size - 2 * gap, this.size - 2 * gap, this.size * 0.16);
    pen.fill();
  }
  returned(piece) { this.cell(piece, EMPTY, 0.08); }
  started(piece, colour) { this.cell(piece, colour, 0.32); }
  finished(piece, colour) { this.cell(piece, colour, 0.08); }
}

// A grid where most pieces come back empty and one of them has the answer.
class HuntView extends GridView {
  finished(piece, colour, value) {
    super.finished(piece, colour);
    if (value !== null) {
      find("reveal").textContent = value;
      find("reveal").hidden = false;
    }
  }
}

// Pieces are tiles of a picture. Results are raw RGB bytes.
class ImageView {
  constructor({ view }) {
    this.tiles = view.tiles; // [x, y, width, height] for each piece
    canvas.width = view.width;
    canvas.height = view.height;
    pen.fillStyle = EMPTY;
    pen.fillRect(0, 0, view.width, view.height);
  }
  fill(piece, colour) {
    const [x, y, width, height] = this.tiles[piece];
    pen.fillStyle = colour;
    pen.fillRect(x, y, width, height);
  }
  returned(piece) { this.fill(piece, EMPTY); }
  started(piece, colour) { this.fill(piece, colour); }
  finished(piece, _colour, value) {
    const [x, y, width, height] = this.tiles[piece];
    const rgb = atob(value.__bytes__);
    const image = pen.createImageData(width, height);
    for (let from = 0, to = 0; from < rgb.length; from += 3, to += 4) {
      image.data[to] = rgb.charCodeAt(from);
      image.data[to + 1] = rgb.charCodeAt(from + 1);
      image.data[to + 2] = rgb.charCodeAt(from + 2);
      image.data[to + 3] = 255;
    }
    pen.putImageData(image, x, y);
  }
}

// A table of scores from 0 to 1. Brighter is better, and the best one gets a ring.
class HeatView {
  constructor({ view }) {
    Object.assign(this, view); // rows, columns, row_name, column_name
    this.wide = 128;
    this.tall = 72;
    this.left = 170;
    this.top = 84;
    this.best = null;
    this.scores = [];
    canvas.width = this.left + this.columns.length * this.wide + 24;
    canvas.height = this.top + this.rows.length * this.tall + 24;
    pen.fillStyle = "#fff";
    pen.font = "600 22px Bricolage, sans-serif";
    pen.textBaseline = "middle";
    pen.textAlign = "center";
    pen.fillText(this.column_name, this.left + (this.columns.length * this.wide) / 2, 26);
    this.columns.forEach((name, i) => pen.fillText(name, this.left + (i + 0.5) * this.wide, 62));
    pen.textAlign = "right";
    this.rows.forEach((name, i) => pen.fillText(name, this.left - 18, this.top + (i + 0.5) * this.tall));
    pen.textAlign = "left";
    pen.fillText(this.row_name, 20, 62);
    for (let piece = 0; piece < this.rows.length * this.columns.length; piece++) this.returned(piece);
  }
  box(piece) {
    const x = this.left + (piece % this.columns.length) * this.wide;
    const y = this.top + Math.floor(piece / this.columns.length) * this.tall;
    return [x + 3, y + 3, this.wide - 6, this.tall - 6];
  }
  cell(piece, colour) {
    const [x, y, wide, tall] = this.box(piece);
    pen.fillStyle = colour;
    pen.clearRect(x - 3, y - 3, wide + 6, tall + 6);
    pen.beginPath();
    pen.roundRect(x, y, wide, tall, 10);
    pen.fill();
  }
  returned(piece) { this.cell(piece, EMPTY); }
  started(piece, colour) { this.cell(piece, colour); }
  finished(piece, _colour, score) {
    this.scores[piece] = score;
    const previous = this.best;
    if (previous === null || score > this.scores[previous]) this.best = piece;
    this.score(piece);
    if (previous !== null && previous !== this.best) this.score(previous);
  }
  score(piece) {
    const score = this.scores[piece];
    // Deep blue to ice to candlelight. 0.5 is a coin flip, so that's the bottom of the scale.
    const place = Math.min(1, Math.max(0, (score - 0.5) * 2)) ** 3;
    const [from, to, part] = place < 0.5 ? ["#3a4cae", "#a9d8ff", place * 2] : ["#a9d8ff", "#ffd166", place * 2 - 1];
    this.cell(piece, `color-mix(in oklab, ${to} ${Math.round(part * 100)}%, ${from})`);
    const [x, y, wide, tall] = this.box(piece);
    pen.fillStyle = place > 0.3 ? "#141c44" : "#fff";
    pen.textAlign = "center";
    pen.fillText(`${(score * 100).toFixed(1)}%`, x + wide / 2, y + tall / 2);
    if (piece === this.best) {
      pen.strokeStyle = "#fff";
      pen.lineWidth = 5;
      pen.stroke();
    }
  }
}

const VIEWS = { grid: GridView, hunt: HuntView, image: ImageView, heat: HeatView };

// ---- wizlets along the bottom ----

function addWizlet({ id, name, colour, ready, pieces }, here = true) {
  const item = document.createElement("li");
  const post = document.createElement("div");
  const label = document.createElement("span");
  const badge = document.createElement("b");
  const wizard = makeWizard(ready ? "awake" : "asleep", hasBeard(name));
  post.className = "post";
  post.style.setProperty("--colour", colour);
  badge.textContent = pieces;
  label.textContent = name;
  post.append(wizard, badge);
  const gettingReady = document.createElement("small");
  gettingReady.className = "getting-ready";
  gettingReady.textContent = "getting their wand ready…";
  gettingReady.hidden = ready;
  item.append(post, label, gettingReady);
  wizlets.set(id, {
    name,
    colour,
    pieces,
    item,
    wizard,
    badge,
    ready,
    here,
    gettingReady,
  });
  if (here) find("wizlets").append(item);
}

function mood(id, next) {
  const wizlet = wizlets.get(id);
  if (wizlet) wizlet.wizard.dataset.mood = next;
}

function countHere() {
  return document.querySelectorAll("#wizlets li:not(.gone)").length;
}

function headcount() {
  const here = countHere();
  return here === 1 ? "1 wizlet casting" : `${here} wizlets casting`;
}

function showStatus() {
  const gettingReady = [...wizlets.values()].filter(
    (wizlet) => wizlet.here && !wizlet.ready,
  ).length;
  const note = gettingReady
    ? `${gettingReady} ${gettingReady === 1 ? "wizlet is" : "wizlets are"} still getting ready…`
    : "";
  const status = startedAt === null ? waiting : headcount();
  find("status").textContent = note ? `${status} · ${note}` : status;
}

// ---- messages from the party ----

function setJob(next) {
  job = next;
  savePicture.hidden = true;
  done = 0;
  startedAt = null;
  view = new VIEWS[job.view.kind](job);
  canvas.classList.toggle("picture", job.view.kind === "image");
  find("title").textContent = job.title;
  find("reveal").hidden = true;
  find("seconds").textContent = "0.0";
  for (const wizlet of wizlets.values()) {
    wizlet.pieces = 0;
    wizlet.badge.textContent = 0;
  }
  showProgress();
}

function showProgress() {
  find("pieces").textContent = job ? `${done}/${job.total}` : 0;
}

function pieceDone(piece, id, value) {
  const wizlet = wizlets.get(id);
  done += 1;
  view.finished(piece, wizlet.colour, value ? JSON.parse(value) : null);
  showProgress();
}

function downloadPicture() {
  const safeTitle = (job?.title || "picture")
    .replace(/[<>:"/\\|?*\x00-\x1F]/g, "_")
    .replace(/[. ]+$/g, "");

  const link = document.createElement("a");
  link.download = `${safeTitle || "picture"}.png`;
  link.href = canvas.toDataURL("image/png");
  link.click();
}

savePicture.addEventListener("click", downloadPicture);

const onMessage = {
  hello(state) {
    find("url").textContent = state.url;
    find("qr").innerHTML = state.qr;
    find("wizlets").replaceChildren();
    wizlets.clear();
    job = null;
    savePicture.hidden = true;
    for (const wizlet of state.wizlets) addWizlet(wizlet, state.here.includes(wizlet.id));
    waiting = state.job ? "Waiting for wizlets" : "Waiting for a spell";
    if (!state.job) {
      showStatus();
      return showProgress();
    }
    setJob(state.job);
    for (const wizlet of state.wizlets) {
      wizlets.get(wizlet.id).pieces = wizlet.pieces;
      wizlets.get(wizlet.id).badge.textContent = wizlet.pieces;
    }
    for (const [piece, id] of state.running) view.started(piece, wizlets.get(id).colour);
    for (const [piece, id, value] of state.done) pieceDone(piece, id, value);
    if (state.elapsed !== null) startedAt = performance.now() - state.elapsed * 1000;
    showStatus();
  },
  join({ wizlet }) {
    addWizlet(wizlet);
    sounds.join();
    showStatus();
  },
  ready({ wizlet }) {
    const entry = wizlets.get(wizlet);
    if (entry) {
      entry.ready = true;
      entry.gettingReady.hidden = true;
    }
    mood(wizlet, "awake");
    showStatus();
  },
  leave({ wizlet, returned }) {
    mood(wizlet, "gone");
    const entry = wizlets.get(wizlet);
    entry.here = false;
    entry.gettingReady.hidden = true;
    const { item } = entry;
    item.classList.add("gone");
    setTimeout(() => item.remove(), 4000);
    if (view) returned.forEach((piece) => view.returned(piece));
    showStatus();
  },
  job({ job, needs }) {
    setJob(job);
    waiting =
      needs === 1
        ? "Starts when the first wizlet is ready"
        : `Starts when ${needs} wizlets are ready`;
    showStatus();
  },
  go() {
    startedAt = performance.now();
    showStatus();
  },
  start({ piece, wizlet }) {
    view.started(piece, wizlets.get(wizlet).colour);
    mood(wizlet, "busy");
  },
  done({ piece, wizlet, value }) {
    pieceDone(piece, wizlet, value);
    sounds.piece(done, job && job.total);
    const worker = wizlets.get(wizlet);
    worker.pieces += 1;
    worker.badge.textContent = worker.pieces;
  },
  finish({ seconds }) {
    startedAt = null;
    savePicture.hidden = false;
    find("seconds").textContent = seconds.toFixed(1);
    const best = [...wizlets.values()].reduce((a, b) => (b.pieces > a.pieces ? b : a));
    waiting = `Done. ${best.name} cast the most.`;
    showStatus();
    sounds.finish();
    for (const id of wizlets.keys()) if (!wizlets.get(id).item.classList.contains("gone")) mood(id, "happy");
  },
  failed({ error }) {
    startedAt = null;
    waiting = `The spell fizzled: ${error.trim().split("\n").pop()}`;
    showStatus();
  },
};

function connect() {
  const socket = new WebSocket(`ws://${location.host}${location.pathname}/ws`);
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    onMessage[message.type](message);
  };
  socket.onclose = () => {
    startedAt = null;
    waiting = "Waiting for a spell";
    find("status").textContent = "The party has ended";
    setTimeout(connect, 2000);
  };
}

letItSnow(60);

setInterval(() => {
  if (startedAt !== null) find("seconds").textContent = ((performance.now() - startedAt) / 1000).toFixed(1);
}, 100);

// The table view writes on the canvas, so its font has to be there first.
document.fonts.load("600 22px Bricolage").finally(connect);
