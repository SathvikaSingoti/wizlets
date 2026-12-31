const find = (id) => document.getElementById(id);
const canvas = find("view");
const pen = canvas.getContext("2d");
const savePicture = find("save-picture");
const EMPTY = "#222d66";

const wizlets = new Map(); // id -> { name, colour, pieces, item, wizard, badge }
let job = null;
let view = null;
let done = 0;
let winner = null;
let startedAt = null;
let waiting = "Waiting for a spell";

const copyLink = find("copy-link");
let copyTimer;

copyLink.addEventListener("click", async () => {
  const url = find("url");
  try {
    await navigator.clipboard.writeText(url.textContent);
    copyLink.textContent = "Copied";
  } catch {
    // Leave the full link selected for manual copying if the browser blocks clipboard access.
    window.getSelection().selectAllChildren(url);
    copyLink.textContent = "Copy manually";
  }
  clearTimeout(copyTimer);
  copyTimer = setTimeout(() => {
    copyLink.textContent = "Copy link";
  }, 1600);
});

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

// The ten most common words so far. Counting is quick, so pieces wait in line and
// one is added per frame. Otherwise the bars would jump straight to the end.
class WordsView {
  constructor({ total }) {
    this.total = total;
    this.done = 0;
    this.line = [];
    this.counts = new Map();
    canvas.width = 1100;
    canvas.height = 720;
    this.draw();
  }
  returned() {}
  started() {}
  finished(_piece, _colour, words) {
    this.line.push(words);
    if (this.line.length === 1) requestAnimationFrame(() => this.add());
  }
  add() {
    if (view !== this) return; // another job has the canvas now
    this.done += 1;
    for (const [word, count] of Object.entries(this.line[0])) {
      this.counts.set(word, (this.counts.get(word) ?? 0) + count);
    }
    this.draw();
    this.line.shift();
    if (this.line.length) requestAnimationFrame(() => this.add());
  }
  draw() {
    const top = [...this.counts].sort((a, b) => b[1] - a[1]).slice(0, 10);
    // The longest bar only fills the row when every piece is in, so you can see them grow.
    const share = this.done / this.total / (top[0]?.[1] ?? 1);
    pen.clearRect(0, 0, canvas.width, canvas.height);
    pen.font = "600 30px Bricolage, sans-serif";
    pen.textBaseline = "middle";
    for (let row = 0; row < 10; row++) {
      const y = 26 + row * 68;
      this.bar(y, 1, EMPTY);
      if (!top[row]) continue;
      const [word, count] = top[row];
      this.bar(y, count * share, row === 0 ? "#ffd166" : "#a9d8ff");
      pen.fillStyle = "#fff";
      pen.textAlign = "right";
      pen.fillText(word, 200, y + 28);
      pen.textAlign = "left";
      pen.fillText(count.toLocaleString("en"), 950, y + 28);
    }
  }
  bar(y, part, colour) {
    pen.fillStyle = colour;
    pen.beginPath();
    pen.roundRect(224, y, 700 * part, 56, 10);
    pen.fill();
  }
}

const VIEWS = {
  grid: GridView,
  hunt: HuntView,
  image: ImageView,
  heat: HeatView,
  words: WordsView,
};

// ---- wizlets along the bottom ----

function formatBadge(pieces, timedPieces, seconds) {
  if (seconds <= 0) return String(pieces);
  const rate = timedPieces / seconds;
  const speed = rate < 0.1 ? "<0.1" : rate.toFixed(rate < 10 ? 1 : 0);
  return `${pieces} · ${speed}/s`;
}

function addWizlet({ id, name, colour, ready, pieces }, here = true) {
  const item = document.createElement("li");
  const post = document.createElement("div");
  const label = document.createElement("span");
  const badge = document.createElement("b");
  const podium = document.createElement("span");
  const wizard = makeWizard(ready ? "awake" : "asleep", hasBeard(name));
  post.className = "post";
  post.style.setProperty("--colour", colour);
  badge.textContent = pieces;
  podium.className = "podium";
  podium.hidden = true;
  label.textContent = name;
  post.append(wizard, podium, badge);
  const gettingReady = document.createElement("small");
  gettingReady.className = "getting-ready";
  gettingReady.textContent = "getting their wand ready…";
  gettingReady.hidden = ready;
  item.append(post, label, gettingReady);
  wizlets.set(id, {
    name,
    colour,
    pieces,
    timedPieces: 0,
    firstStart: null,
    item,
    post,
    wizard,
    badge,
    podium,
    ready,
    here,
    gettingReady,
  });
  if (here) find("wizlets").append(item);
}

const PODIUM_LABELS = ["1st", "2nd", "3rd"];

function podiumPlaces(entries) {
  const ranked = entries
    .filter((entry) => entry.here && entry.pieces > 0)
    .sort((a, b) => b.pieces - a.pieces);
  const places = new Map();
  let place = 1;
  for (let i = 0; i < ranked.length; i++) {
    if (i > 0 && ranked[i].pieces < ranked[i - 1].pieces) place = i + 1;
    if (place > 3) break;
    places.set(ranked[i].id, place);
  }
  return places;
}

function clearPodium() {
  for (const wizlet of wizlets.values()) {
    wizlet.podium.hidden = true;
    wizlet.podium.textContent = "";
    delete wizlet.item.dataset.place;
  }
}

function applyPodium() {
  clearPodium();
  const places = podiumPlaces(
    [...wizlets.entries()].map(([id, wizlet]) => ({
      id,
      here: wizlet.here && !wizlet.item.classList.contains("gone"),
      pieces: wizlet.pieces,
    })),
  );
  for (const [id, place] of places) {
    const wizlet = wizlets.get(id);
    if (!wizlet) continue;
    wizlet.item.dataset.place = String(place);
    wizlet.podium.textContent = PODIUM_LABELS[place - 1];
    wizlet.podium.hidden = false;
  }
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

function celebrate(finder) {
  finder.item.classList.add("winner");
  const burst = document.createElement("div");
  burst.className = "burst";
  burst.setAttribute("aria-hidden", "true");
  const count = 10;
  for (let i = 0; i < count; i++) {
    const spark = document.createElement("i");
    const angle = (Math.PI * 2 * i) / count + (i % 2 ? 0.15 : -0.15);
    const radius = i % 2 ? 46 : 36;
    spark.style.setProperty("--dx", `${Math.round(Math.cos(angle) * radius)}px`);
    spark.style.setProperty("--dy", `${Math.round(Math.sin(angle) * radius)}px`);
    burst.append(spark);
  }
  finder.post.append(burst);
}

// ---- messages from the party ----

function setJob(next) {
  job = next;
  savePicture.hidden = true;
  done = 0;
  winner = null;
  startedAt = null;
  view = new VIEWS[job.view.kind](job);
  canvas.classList.toggle("picture", job.view.kind === "image");
  find("title").textContent = job.title;
  find("reveal").hidden = true;
  find("seconds").textContent = "0.0";
  for (const wizlet of wizlets.values()) {
    wizlet.pieces = 0;
    wizlet.timedPieces = 0;
    wizlet.firstStart = null;
    wizlet.badge.textContent = 0;
    wizlet.item.classList.remove("winner");
    wizlet.post.querySelector(".burst")?.remove();
  }
  clearPodium();
  showProgress();
}

function showProgress() {
  find("pieces").textContent = job ? `${done}/${job.total}` : 0;
}

function pieceDone(piece, id, value) {
  const wizlet = wizlets.get(id);
  done += 1;
  const parsed = value ? JSON.parse(value) : null;
  view.finished(piece, wizlet.colour, parsed);
  if (view instanceof HuntView && parsed !== null) winner = id;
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
    copyLink.disabled = !state.url;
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
    const worker = wizlets.get(wizlet);
    worker.firstStart ??= performance.now();
    view.started(piece, worker.colour);
    mood(wizlet, "busy");
  },
  done({ piece, wizlet, value }) {
    pieceDone(piece, wizlet, value);
    const worker = wizlets.get(wizlet);
    worker.pieces += 1;
    // A dashboard opened mid job has counts but no timing for earlier pieces.
    if (worker.firstStart === null) {
      worker.badge.textContent = worker.pieces;
      return;
    }
    worker.timedPieces += 1;
    const seconds = (performance.now() - worker.firstStart) / 1000;
    worker.badge.textContent = formatBadge(worker.pieces, worker.timedPieces, seconds);
  },
  finish({ seconds }) {
    startedAt = null;
    savePicture.hidden = false;
    find("seconds").textContent = seconds.toFixed(1);
    const active = [...wizlets.values()].filter(
      (wizlet) => wizlet.here && !wizlet.item.classList.contains("gone") && wizlet.pieces > 0,
    );
    const best = active.length
      ? active.reduce((a, b) => (b.pieces > a.pieces ? b : a))
      : null;
    const finder = winner !== null ? wizlets.get(winner) : null;
    waiting = finder
      ? `Done. ${finder.name} found it!`
      : best
        ? `Done. ${best.name} cast the most.`
        : "Done.";
    showStatus();
    applyPodium();
    for (const id of wizlets.keys()) if (!wizlets.get(id).item.classList.contains("gone")) mood(id, "happy");
    if (finder && !finder.item.classList.contains("gone")) celebrate(finder);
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
