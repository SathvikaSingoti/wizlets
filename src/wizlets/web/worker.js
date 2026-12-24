// Runs Python off to the side, so the page stays alive while a piece is being computed.
import { loadPyodide } from "/pyodide/pyodide.mjs";

let python;
let callPiece;

const starting = (async () => {
  const runtime = fetch("/static/runtime.py").then((answer) => answer.text());
  const files = new URL("/pyodide/", location.href).href;
  python = await loadPyodide({ indexURL: files, packageBaseUrl: files });
  python.runPython(await runtime);
  postMessage({ type: "ready" });
})();

async function loadPackages(names) {
  // Pyodide only logs download problems, so collect them and complain properly.
  const problems = [];
  await python.loadPackage(names, { errorCallback: (text) => problems.push(text) });
  if (problems.length) throw new Error(`Couldn't load ${names.join(", ")}: ${problems.join(" ")}`);
}

async function prepare(job) {
  callPiece = null;
  let problem = null;
  try {
    if (job.packages.length) await loadPackages(job.packages);
    python.globals.set("_source", job.source);
    python.globals.set("_name", job.name);
    python.runPython("_function = load(_source, _name)");
  } catch (error) {
    problem = String(error);
  }
  callPiece = (item) => {
    if (problem) return [false, problem];
    python.globals.set("_item", item);
    const answer = python.runPython("call(_function, _item)");
    const pair = answer.toJs();
    answer.destroy();
    return pair;
  };
}

// Messages are handled strictly one after another.
let line = starting.catch((error) => postMessage({ type: "broken", error: String(error) }));

onmessage = ({ data }) => {
  line = line.then(async () => {
    if (data.type === "job") return prepare(data);
    const [worked, text] = callPiece(data.item);
    postMessage({
      type: worked ? "result" : "error",
      job: data.job,
      piece: data.piece,
      [worked ? "value" : "error"]: text,
    });
  });
};
