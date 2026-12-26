import { words } from "/static/i18n.js";
import * as pdfjs from "/static/vendor/pdf.min.mjs";
pdfjs.GlobalWorkerOptions.workerSrc = "/static/vendor/pdf.worker.min.mjs";

const $ = (s) => document.querySelector(s);
const token = $("meta[name=thesis-token]").content;
const store = {
  get(k, d) { try { return localStorage.getItem("tk-" + k) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem("tk-" + k, v); } catch { /* private window */ } },
};
let lang = store.get("lang", (navigator.language || "en").startsWith("id") ? "id" : "en");
const t = (k) => words[lang][k] ?? words.en[k] ?? k;

function el(tag, props = {}, ...kids) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}
function toast(message) {
  const box = $("#toast");
  box.textContent = message; box.hidden = false;
  clearTimeout(toast.timer); toast.timer = setTimeout(() => (box.hidden = true), 5000);
}
async function api(path, options) {
  let reply;
  try { reply = await fetch("/api/" + path, options); } catch { throw new Error(t("offline")); }
  if (reply.status === 403) throw new Error(t("offline"));
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error || reply.statusText);
  return data;
}
const post = (path, data = {}) => api(path, { method: "POST", headers: { "X-Thesis-Token": token }, body: JSON.stringify(data) });
const postFile = (path, file) => api(path, { method: "POST", headers: { "X-Thesis-Token": token }, body: file });
const guard = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };

function translate() {
  const scope = $("#scope").value || "all";
  $("#scope").replaceChildren(el("option", { value: "all", textContent: t("wholeThesis") }), el("option", { value: "one", textContent: t("thisChapter") }));
  $("#scope").value = scope;
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-t]").forEach((n) => (n.textContent = t(n.dataset.t)));
  document.querySelectorAll(".lang").forEach((n) => (n.textContent = t("other")));
  $("#insert").replaceChildren(el("option", { value: "", textContent: t("insert") }),
    ...["section", "subsection", "figure", "table", "excelTable", "equation", "list", "cite", "doiRef", "ref", "comment", "note"].map((k) => el("option", { value: k, textContent: t(k) })));
}

/* A dialog that only shows things; its buttons act by themselves */
function show(title, body, wide) {
  $("#dialog").classList.toggle("wide", !!wide);
  return ask(title, body, null).finally(() => $("#dialog").classList.remove("wide"));
}
const closeDialog = () => $("#dialog").close("cancel");

/* One dialog for questions. Resolves to null, or to {value} */
function ask(title, body, okText, { danger = false, cancelText } = {}) {
  const d = $("#dialog");
  $("#dialog-title").textContent = title;
  $("#dialog-body").replaceChildren(...[].concat(body));
  $("#dialog-ok").textContent = okText || t("ok");
  $("#dialog-ok").hidden = okText === null;
  d.querySelector("[value=cancel]").textContent = cancelText || (okText === null ? t("close") : t("cancel"));
  d.returnValue = "cancel";
  d.showModal();
  const input = d.querySelector("#dialog-body input, #dialog-body textarea");
  if (input) { input.focus(); input.select(); } else if (danger) d.querySelector("[value=cancel]").focus();
  return new Promise((done) => d.addEventListener("close", () => done(d.returnValue === "ok" ? { value: input?.value.trim() } : null), { once: true }));
}
// Enter in a text box should confirm, not press the first button (Cancel)
$("#dialog").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.tagName === "INPUT") { e.preventDefault(); $("#dialog").close("ok"); }
});

/* ---------------------------------------------------------------- home */
async function home() {
  $("#home").hidden = false;
  const data = await api("home");
  $("#no-latex").hidden = data.ready;
  $("#projects").replaceChildren(...data.projects.map((p) => el("li", {}, el("a", { href: "/edit/" + encodeURIComponent(p), textContent: p }))));
  $("#no-projects").hidden = data.projects.length > 0;
  const form = $("#new-form"), pick = form.template;
  pick.replaceChildren(...Object.entries(data.templates).map(([k, m]) => el("option", { value: k, textContent: m.name })));
  const note = () => ($("#template-note").textContent = data.templates[pick.value].note);
  pick.onchange = note; note();
  const go = (name) => (location.href = "/edit/" + encodeURIComponent(name));
  form.onsubmit = guard(async (e) => {
    e.preventDefault();
    const f = new FormData(form), details = {};
    for (const k of ["thesisauthor", "thesistitle", "university"]) details[k] = f.get(k);
    go((await post("new", { name: f.get("name"), template: f.get("template"), details })).name);
  });
  const imp = $("#import-form");
  imp.zip.onchange = () => { if (imp.zip.files[0] && !imp.elements.name.value) imp.elements.name.value = imp.zip.files[0].name.replace(/\.zip$/i, ""); };
  imp.onsubmit = guard(async (e) => {
    e.preventDefault();
    go((await postFile("import?name=" + encodeURIComponent(imp.elements.name.value), imp.zip.files[0])).name);
  });
}

/* ---------------------------------------------------------------- editor */
const S = { name: "", files: [], main: "", path: null, stamp: null, dirty: false, symbols: { labels: [], cites: [] }, problems: [], building: false, again: false };
const P = (what) => `p/${encodeURIComponent(S.name)}/${what}`;
let cm;
const docs = new Map(); // keeps undo history and cursor per file

async function openEditor(name) {
  S.name = name;
  document.title = name + " | SeruTeX";
  $("#project-name").textContent = name;
  $("#editor").hidden = false;
  $("#auto").checked = store.get("auto", "1") === "1";
  $("#auto").onchange = (e) => store.set("auto", e.target.checked ? "1" : "0");
  for (const k of ["tree", "pdf"]) { const w = store.get("w-" + k); if (w) $("#panes").style.setProperty("--" + k, w); }
  cm = CodeMirror($("#source"), {
    mode: "stex", lineNumbers: true, lineWrapping: true, matchBrackets: true, autoCloseBrackets: "()[]{}$$", styleActiveLine: true,
    inputStyle: "contenteditable", spellcheck: true, indentUnit: 2, tabSize: 2,
    extraKeys: {
      "Ctrl-S": () => build(), "Cmd-S": () => build(), "Ctrl-Enter": () => build(), "Cmd-Enter": () => build(),
      "Ctrl-B": () => insert("bold"), "Cmd-B": () => insert("bold"), "Ctrl-I": () => insert("italic"), "Cmd-I": () => insert("italic"),
      "Ctrl-/": "toggleComment", "Cmd-/": "toggleComment", "Ctrl-Space": () => complete(), "Tab": (c) => c.somethingSelected() ? c.indentSelection("add") : c.replaceSelection("  "),
    },
  });
  cm.on("change", (c, ch) => {
    if (ch.origin === "setValue") return;
    S.dirty = true; $("#save-state").textContent = t("unsaved");
    clearTimeout(S.saveTimer);
    S.saveTimer = setTimeout(guard(async () => { if (await save() && $("#auto").checked) build(); }), 1500);
  });
  cm.on("paste", (c, e) => {
    const files = [...(e.clipboardData?.files || [])].filter((f) => f.type.startsWith("image/"));
    if (files.length) { e.preventDefault(); guard(pasteImage)(files[0]); }
  });
  cm.on("inputRead", (c, ch) => { if (/[{,\w:]/.test(ch.text[0] || "") && context()) complete(); });
  const data = await refresh();
  await openFile(store.get("file-" + name, data.main)).catch(() => openFile(data.main));
  if (data.pdf) await showPdf(data.pdf); else build();
}
async function refresh() {
  const data = await api(P("files"));
  S.files = data.files; S.main = data.main;
  $("#project-name").title = data.folder; S.tools = data.tools; $("#sync").hidden = !data.sync;
  drawTree();
  loadSymbols();
  return data;
}
const loadSymbols = guard(async () => { S.symbols = await api(P("symbols")); });

function drawTree() {
  const open = new Set([...document.querySelectorAll("#tree details")].filter((d) => !d.open).map((d) => d.dataset.dir));
  const top = {};
  for (const f of S.files) {
    let at = top; const parts = f.path.split("/");
    for (const dir of parts.slice(0, -1)) at = at["/" + dir] ??= {};
    at[parts.at(-1)] = f;
  }
  const draw = (node, prefix) => Object.entries(node).sort(([a], [b]) => (b[0] === "/") - (a[0] === "/") || a.localeCompare(b)).map(([k, v]) => {
    if (k[0] === "/") {
      const dir = prefix + k.slice(1), d = el("details", { open: !open.has(dir) }, el("summary", { textContent: k.slice(1) }), el("div", {}, ...draw(v, dir + "/")));
      d.dataset.dir = dir; return d;
    }
    return el("div", { className: "file" + (v.path === S.path ? " on" : "") },
      el("button", { textContent: k, title: v.path, onclick: guard(() => openFile(v.path)) }),
      el("button", { className: "more", textContent: "⋯", ariaLabel: `${t("fileOptions")}: ${k}`, onclick: guard(() => fileMenu(v.path)) }));
  });
  $("#tree").replaceChildren(...draw(top, ""));
}
async function openFile(path, line) {
  if (path !== S.path) {
    await save();
    const f = S.files.find((x) => x.path === path) || (() => { throw new Error(path + " ?"); })();
    if (f.kind === "text") {
      const data = await api(P("file?path=" + encodeURIComponent(path)));
      const text = data.text.replace(/\r\n?/g, "\n"), mode = path.endsWith(".py") ? "python" : /\.(tex|cls|sty|tikz|bib)$/.test(path) ? "stex" : null;
      let doc = docs.get(path);
      if (!doc || doc.getValue() !== text) docs.set(path, (doc = CodeMirror.Doc(text, mode)));
      S.stamp = data.stamp;
      $("#viewer").hidden = true; $("#source").hidden = false;
      cm.swapDoc(doc); cm.refresh();
    } else {
      const url = `/raw/${encodeURIComponent(S.name)}/${path.split("/").map(encodeURIComponent).join("/")}`;
      $("#viewer").replaceChildren(f.kind === "view" ? (path.toLowerCase().endsWith(".pdf") ? el("iframe", { src: url, title: path }) : el("img", { src: url, alt: path })) : el("p", { textContent: t("cannotShow") }));
      $("#viewer").hidden = false; $("#source").hidden = true;
      S.stamp = null;
    }
    S.path = path; S.dirty = false;
    $("#save-state").textContent = "";
    store.set("file-" + S.name, path);
    drawTree();
  }
  if (line) {
    const l = Math.min(line, cm.lineCount()) - 1;
    cm.setCursor(l, 0); cm.scrollIntoView({ line: l, ch: 0 }, cm.getScrollInfo().clientHeight / 3); cm.focus();
    cm.addLineClass(l, "background", "flash"); setTimeout(() => cm.removeLineClass(l, "background", "flash"), 1500);
  }
}
/* Saves never overlap: a second call waits for the first */
let saving = Promise.resolve(true);
const save = (force) => (saving = saving.catch(() => {}).then(() => saveNow(force)));
async function saveNow(force = false) {
  clearTimeout(S.saveTimer);
  if (!S.dirty || !S.path) return true;
  const text = cm.getValue(), path = S.path;
  $("#save-state").textContent = t("saving");
  const r = await post(P("save"), { path, text, stamp: S.stamp, force }).catch((e) => { $("#save-state").textContent = t("unsaved"); throw e; });
  if (r.conflict) {
    const keep = await ask(t("conflictTitle"), el("p", { textContent: t("conflict") }), t("keepMine"), { cancelText: t("loadOther") });
    if (keep) return saveNow(true);
    const other = await api(P("file?path=" + encodeURIComponent(path)));
    cm.setValue(other.text.replace(/\r\n?/g, "\n")); S.stamp = other.stamp;
  } else {
    S.stamp = r.stamp;
    if (cm.getValue() !== text) return true; // more was typed meanwhile; the timer saves it
  }
  S.dirty = false; $("#save-state").textContent = t("saved");
  return true;
}
async function build() {
  if (S.building) { S.again = true; return; }
  S.building = true;
  const button = $("[data-act=build]");
  button.disabled = true; button.textContent = t("working");
  try {
    await save();
    const only = $("#scope").value === "one" && S.path?.endsWith(".tex") ? S.path : null;
    const r = await post(P("build"), { only });
    if (only && !r.only) toast(t("notInChapter"));
    setProblems(r.issues, false);
    if (r.pdf) await showPdf(Date.now());
    loadSymbols();
  } catch (e) { toast(e.message); }
  button.disabled = false; button.textContent = t("recompile");
  S.building = false;
  if (S.again) { S.again = false; build(); }
}
function setProblems(list, show) {
  S.problems = list;
  const errors = list.filter((i) => i.level === "error").length, b = $("#problem-count");
  b.hidden = !list.length; b.className = "quiet" + (errors ? " bad" : "");
  b.textContent = `${t("problems")}: ${errors || list.length}`;
  $("#problems-title").textContent = t("problems");
  $("#problem-list").replaceChildren(...(list.length ? list.map((i) => el("li", {}, el("button", { className: i.level, onclick: guard(async () => { if (i.file) await openFile(i.file, i.line); }) },
    el("b", { textContent: t(i.level) + "  " }), i.message, ...(i.hint ? [el("span", { className: "hint", textContent: t("hints")[i.hint] })] : []), ...(i.file ? [el("small", { textContent: i.file + (i.line ? ":" + i.line : "") })] : [])))) : [el("li", {}, el("button", { textContent: t("noProblems") }))]));
  if (show) $("#problems").hidden = false;
  if (!list.length && !show) $("#problems").hidden = true;
}

/* ---------------------------------------------------------------- inserting and completing */
const snippets = {
  bold: ["\\textbf{", "}"], italic: ["\\textit{", "}"], section: ["\\section{", "}\n"], subsection: ["\\subsection{", "}\n"],
  equation: ["\\begin{equation}\n  ", "\n  \\label{eq:}\n\\end{equation}\n"], list: ["\\begin{itemize}\n  \\item ", "\n\\end{itemize}\n"],
  cite: ["\\citep{", "}"], ref: ["\\ref{", "}"],
  figure: ["\\begin{figure}[htbp]\n  \\centering\n  \\includegraphics[width=0.85\\linewidth]{", "}\n  \\caption{@}\n  \\label{fig:}\n\\end{figure}\n"],
  table: ["\\begin{table}[htbp]\n  \\centering\n  \\caption{@}\n  \\label{tab:}\n  \\begin{tabular}{lrr}\n    \\toprule\n    ", " & A & B \\\\\n    \\midrule\n    x & 1 & 2 \\\\\n    \\bottomrule\n  \\end{tabular}\n\\end{table}\n"],
  note: ["% NOTE: ", ""],
};
const special = { excelTable: guard(excelTable), doiRef: guard(doiRef), comment: guard(addComment) };
function insert(kind) {
  if ($("#source").hidden) return;
  if (special[kind]) return special[kind]();
  const [a, b] = snippets[kind].map((s) => s.replace("@", t("captionHere"))), sel = cm.getSelection(), from = cm.getCursor("from");
  cm.replaceSelection(a + sel + b);
  const lines = (a + sel).split("\n");
  cm.setCursor(from.line + lines.length - 1, (lines.length === 1 ? from.ch : 0) + lines.at(-1).length);
  cm.focus();
  if (["cite", "ref", "figure"].includes(kind)) complete();
}
function context() {
  const cur = cm.getCursor(), before = cm.getLine(cur.line).slice(0, cur.ch);
  const m = /\\(\w*cite\w*|\w*[cC]?ref|includegraphics|input|include)\*?(?:\[[^\]]*\])*\{([^{}]*)$/.exec(before);
  if (!m) return null;
  const typed = m[2].split(",").at(-1).trimStart();
  return { kind: /cite/.test(m[1]) ? "cite" : /ref/.test(m[1]) ? "ref" : m[1] === "includegraphics" ? "graphic" : "tex", typed, cur };
}
function complete() {
  cm.showHint({
    completeSingle: false, closeCharacters: /[}\s]/,
    hint: () => {
      const c = context(); if (!c) return null;
      const want = c.typed.toLowerCase();
      let list;
      if (c.kind === "cite") list = S.symbols.cites.map((x) => ({ text: x.key, search: `${x.key} ${x.title} ${x.who}`, render: (n) => n.append(x.key, el("br"), el("small", { textContent: `${x.who}. ${x.title}` })) }));
      else if (c.kind === "ref") list = S.symbols.labels.map((x) => ({ text: x, search: x }));
      else list = S.files.filter((f) => (c.kind === "graphic" ? /\.(png|jpe?g|pdf|eps)$/i : /\.tex$/i).test(f.path)).map((f) => ({ text: c.kind === "tex" ? f.path.replace(/\.tex$/, "") : f.path, search: f.path }));
      list = list.filter((x) => x.search.toLowerCase().includes(want)).slice(0, 60);
      return { list, from: CodeMirror.Pos(c.cur.line, c.cur.ch - c.typed.length), to: c.cur };
    },
  });
}

const texText = (s) => s.trim().replace(/[\\{}&%$#_^~]/g, (c) => ({ "\\": "\\textbackslash{}", "^": "\\textasciicircum{}", "~": "\\textasciitilde{}" })[c] || "\\" + c);
async function excelTable() {
  const box = el("textarea", { ariaLabel: t("excelTable") });
  if (!await ask(t("excelTable"), [el("p", { className: "muted", textContent: t("pasteExcel") }), box], t("insertTable")) || !box.value.trim()) return;
  // Excel puts cells that hold a tab, a line break or a quote inside "..."
  const rows = [[""]]; let quoted = false;
  const text = box.value.replace(/\r\n?/g, "\n").replace(/\n+$/, "");
  for (let i = 0; i < text.length; i++) {
    const c = text[i], row = rows.at(-1);
    if (quoted) { if (c === '"') { if (text[i + 1] === '"') { row[row.length - 1] += '"'; i++; } else quoted = false; } else row[row.length - 1] += c === "\n" ? " " : c; }
    else if (c === '"' && row.at(-1) === "") quoted = true;
    else if (c === "\t") row.push(""); else if (c === "\n") rows.push([""]); else row[row.length - 1] += c;
  }
  const n = Math.max(...rows.map((r) => r.length));
  const number = (s) => /^[-+\u2212]?[\d.,\s]+%?$/.test(s.trim());
  const spec = Array.from({ length: n }, (_, k) => (rows.length > 1 && rows.slice(1).every((r) => !r[k]?.trim() || number(r[k])) ? "r" : "l")).join("");
  const line = (r) => "    " + Array.from({ length: n }, (_, k) => texText(r[k] || "")).join(" & ") + " \\\\\n";
  cm.replaceSelection("\\begin{table}[htbp]\n  \\centering\n  \\caption{" + t("captionHere") + "}\n  \\label{tab:}\n  \\begin{tabular}{" + spec + "}\n    \\toprule\n" + line(rows[0]) + "    \\midrule\n" + rows.slice(1).map(line).join("") + "    \\bottomrule\n  \\end{tabular}\n\\end{table}\n");
  cm.focus();
}
async function doiRef() {
  const got = await ask(t("doiRef"), [el("p", { className: "muted", textContent: t("doiHow") }), el("input", { ariaLabel: "DOI", placeholder: "10.1002/qj.3803" })], t("addRef"));
  if (!got?.value) return;
  await save();
  const r = await post(P("doi"), { doi: got.value });
  if (!$("#source").hidden && S.path.endsWith(".tex")) cm.replaceSelection(`\\citep{${r.key}}`);
  toast(r.new ? t("refAdded") : t("refKnown")); loadSymbols();
}
async function addComment() {
  const at = cm.getCursor("from").line, box = el("textarea", { ariaLabel: t("commentText"), placeholder: t("commentText") });
  const who = el("input", { value: store.get("who", ""), maxLength: 40 });
  if (!await ask(t("addComment"), [box, el("label", {}, el("span", { textContent: t("yourName") }), who)], t("addComment")) || !box.value.trim()) return;
  const name = who.value.replace(/[\]\s]+/g, " ").trim() || "?"; store.set("who", name);
  const d = new Date(), day = [d.getFullYear(), d.getMonth() + 1, d.getDate()].map((x) => String(x).padStart(2, "0")).join("-");
  cm.replaceRange(`% [COMMENT ${name} ${day}] ${box.value.trim().replace(/\s+/g, " ")}\n`, { line: at, ch: 0 });
}
async function pasteImage(file) {
  const name = `figures/pasted-${new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")}.${file.type === "image/jpeg" ? "jpg" : "png"}`;
  await postFile(P("upload?path=" + encodeURIComponent(name)), file);
  cm.replaceSelection(snippets.figure[0] + name + snippets.figure[1].replace("@", t("captionHere")));
  await refresh();
}

/* ---------------------------------------------------------------- PDF */
const V = { doc: null, zoom: +store.get("zoom", 1), pages: [], seen: null, run: 0 };
async function showPdf(version) {
  const run = ++V.run, box = $("#pdf");
  const stem = S.main.split("/").at(-1).replace(/\.tex$/, ""), url = `/raw/${encodeURIComponent(S.name)}/build/${encodeURIComponent(stem)}.pdf?v=${version}`;
  $("#pdf-open").href = url;
  let doc;
  try { doc = await pdfjs.getDocument({ url, isEvalSupported: false }).promise; } catch { return; }
  if (run !== V.run) return doc.destroy();
  const old = V.doc; V.doc = doc;
  await layout(run);
  old?.destroy();
}
async function layout(run = ++V.run) {
  const box = $("#pdf"), doc = V.doc; if (!doc) return;
  const width = Math.max(200, box.clientWidth - 24) * V.zoom, top = box.scrollTop;
  const pages = [];
  for (let n = 1; n <= doc.numPages; n++) {
    const page = await doc.getPage(n), size = page.getViewport({ scale: 1 });
    if (run !== V.run) return;
    const div = el("div", { className: "page" }), scale = width / size.width;
    div.style.width = width + "px"; div.style.height = size.height * scale + "px";
    div.ondblclick = guard(async (e) => {
      const r = div.getBoundingClientRect();
      const at = (await post(P("to-source"), { page: n, x: (e.clientX - r.left) / scale, y: (e.clientY - r.top) / scale })).at;
      if (at) await openFile(at.file, at.line);
    });
    pages.push({ div, page, scale, drawn: false });
  }
  const draw = async (p) => {
    if (p.drawn) return; p.drawn = true;
    const ratio = Math.min(window.devicePixelRatio || 1, 2), view = p.page.getViewport({ scale: p.scale * ratio });
    const canvas = el("canvas", { width: view.width, height: view.height });
    try { await p.page.render({ canvasContext: canvas.getContext("2d"), viewport: view }).promise; p.div.querySelector("canvas")?.remove(); p.div.prepend(canvas); } catch { p.drawn = false; }
  };
  // draw what will be on screen first, so a rebuild swaps in without a flash
  let y = 12; const first = [];
  for (const p of pages) { const h = parseFloat(p.div.style.height); if (y + h > top && y < top + box.clientHeight) first.push(draw(p)); y += h + 12; }
  await Promise.all(first);
  if (run !== V.run) return;
  V.seen?.disconnect();
  box.replaceChildren(...pages.map((p) => p.div));
  box.scrollTop = top; V.pages = pages;
  V.seen = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && draw(pages.find((p) => p.div === e.target))), { root: box, rootMargin: "600px" });
  pages.forEach((p) => V.seen.observe(p.div));
}
const toPdf = guard(async () => {
  if ($("#source").hidden) return;
  const at = (await post(P("to-pdf"), { path: S.path, line: cm.getCursor().line + 1 })).at, p = at && V.pages[at.page - 1];
  if (!p) return toast(t("noPlace"));
  const h = Math.max(at.h, 10) * p.scale, y = (at.y - at.h) * p.scale;
  $("#pdf").scrollTop = p.div.offsetTop - $("#pdf").offsetTop + y - $("#pdf").clientHeight / 3;
  const mark = el("div", { className: "mark" });
  mark.style.top = y - 2 + "px"; mark.style.height = h + 6 + "px";
  p.div.append(mark); setTimeout(() => mark.remove(), 2300);
});

/* ---------------------------------------------------------------- menus */
async function fileMenu(path) {
  const input = el("input", { value: path }), d = $("#dialog");
  let remove = false;
  const del = el("button", { type: "button", className: "quiet", textContent: t("delete"), onclick: () => { remove = true; d.close("cancel"); } });
  const got = await ask(t("fileOptions"), [el("label", {}, el("span", { textContent: t("newName") }), input), del], t("rename"));
  await save();
  if (remove) {
    if (!await ask(path, el("p", { textContent: t("deleteAsk") }), t("delete"), { danger: true })) return;
    await post(P("delete"), { path });
  } else if (got && got.value && got.value !== path) await post(P("rename"), { path, to: got.value });
  else return;
  if (S.path === path) { S.path = null; S.dirty = false; }
  docs.delete(path);
  await refresh();
  if (!S.path) await openFile(remove ? S.main : got.value);
}
const actions = {
  lang() { lang = lang === "id" ? "en" : "id"; store.set("lang", lang); translate(); if (cm) { drawTree(); setProblems(S.problems, false); } },
  build, "to-pdf": toPdf,
  "close-problems": () => ($("#problems").hidden = true),
  "show-problems": () => setProblems(S.problems, true),
  "zoom-in": () => zoom(1.15), "zoom-out": () => zoom(1 / 1.15),
  async check() { await save(); setProblems((await api(P("check"))).issues, true); },
  search() {
    const input = el("input", { ariaLabel: t("searchFor"), placeholder: t("searchFor"), type: "search" }), list = el("div");
    let timer, turn = 0;
    input.oninput = () => {
      clearTimeout(timer);
      timer = setTimeout(guard(async () => {
        const mine = ++turn, found = (await api(P("search?q=" + encodeURIComponent(input.value)))).found;
        if (mine !== turn) return;
        list.replaceChildren(...(found.length || input.value.trim().length < 2 ? found.map((f) => el("button", { type: "button", className: "hit", onclick: guard(async () => { closeDialog(); await openFile(f.file, f.line); }) }, f.text, el("small", { textContent: `${f.file}:${f.line}` }))) : [el("p", { className: "muted", textContent: t("nothingFound") })]));
      }), 200);
    };
    return save().then(() => show(t("search"), [input, list], true));
  },
  async comments() {
    await save();
    const list = (await api(P("comments"))).comments;
    await show(t("comments"), list.length ? list.map((c) => el("div", { className: "change" },
      el("strong", { textContent: `${c.who}, ${c.when}  ` }), c.text + "\n",
      el("button", { type: "button", textContent: `${c.file}:${c.line}`, onclick: guard(async () => { closeDialog(); await openFile(c.file, c.line); }) }), "    ",
      el("button", { type: "button", textContent: t("resolve"), onclick: guard(async () => {
        closeDialog(); await openFile(c.file, c.line);
        if (cm.getLine(c.line - 1).includes("[COMMENT")) cm.replaceRange("", { line: c.line - 1, ch: 0 }, { line: c.line, ch: 0 });
      }) }))) : el("p", { className: "muted", textContent: t("noComments") }), true);
  },
  async share() {
    await save();
    const give = (what) => guard(async (e) => {
      const b = e.currentTarget; b.disabled = true;
      try {
        const r = await post(P(what));
        el("a", { href: `/raw/${encodeURIComponent(S.name)}/${r.file.split("/").map(encodeURIComponent).join("/")}`, download: r.file.split("/").at(-1) }).click();
        closeDialog();
      } finally { b.disabled = false; }
    });
    await show(t("share"), el("div", { className: "stack" },
      el("button", { type: "button", disabled: !S.tools.word, onclick: give("word") }, el("strong", { textContent: t("shareWord") }), el("span", { className: "hint", textContent: S.tools.word ? t("shareWordNote") : t("shareNoWord") })),
      el("button", { type: "button", onclick: give("zip") }, el("strong", { textContent: t("shareZip") }), el("span", { className: "hint", textContent: t("shareZipNote") }))));
  },
  async sync() {
    await save();
    $("#sync").disabled = true;
    try {
      const r = await post(P("sync"));
      toast(t("synced") + (r.received ? ` ${r.received} ${t("received")}.` : ""));
      if (r.received) await reload();
    } finally { $("#sync").disabled = false; }
  },
  async words() {
    await save();
    const w = await api(P("words")), n = (x) => x.toLocaleString(lang === "id" ? "id-ID" : "en-GB");
    const table = el("table", {}, ...w.rows.map((r) => el("tr", {}, el("td", { textContent: r.file + (r.counted ? "" : ` (${t("notCounted")})`) }), el("td", { className: "n", textContent: n(r.words) }))),
      el("tr", {}, el("td", {}, el("strong", { textContent: t("total") + (w.limit ? ` (${t("limit")} ${n(w.limit)})` : "") })), el("td", { className: "n" }, el("strong", { textContent: n(w.total) }))));
    await ask(t("words"), [table, el("p", { className: "muted", textContent: t("estimate") + " " + w.note })], null);
  },
  async history() {
    await save();
    const list = (await api(P("snapshots"))).snapshots, input = el("input", { placeholder: t("versionLabel"), ariaLabel: t("versionLabel") });
    let back = null, other = null;
    const rows = list.map((s) => el("tr", {}, el("td", { textContent: s.when }), el("td", { textContent: s.label }),
      el("td", {}, el("button", { type: "button", className: "quiet", textContent: t("compare"), onclick: () => { other = s; $("#dialog").close("cancel"); } }), el("button", { type: "button", className: "quiet", textContent: t("restore"), onclick: () => { back = s; $("#dialog").close("cancel"); } }))));
    const got = await ask(t("history"), [input, list.length ? el("table", {}, ...rows) : el("p", { className: "muted", textContent: t("noVersions") })], t("saveVersion"));
    if (other) return compare(other);
    if (back) {
      if (!await ask(`${back.when} ${back.label}`, el("p", { textContent: t("restoreAsk") }), t("restore"), { danger: true })) return;
      await post(P("restore"), { name: back.name });
      await reload();
    } else if (got) { await post(P("snapshot"), { label: got.value }); toast(t("versionSaved")); }
  },
  async "new-file"() {
    const got = await ask(t("newFileName"), el("input", { value: "chapters/", ariaLabel: t("newFileName") }), t("create1"));
    if (!got?.value) return;
    const path = /\.\w+$/.test(got.value) ? got.value : got.value + ".tex";
    await post(P("create"), { path }); await refresh(); await openFile(path);
  },
  upload: () => $("#upload-input").click(),
};
async function reload() { // files changed on disk: read them again
  const path = S.path; S.path = null; S.dirty = false; docs.clear();
  await refresh(); await openFile(S.files.some((f) => f.path === path) ? path : S.main); build();
}
async function compare(version) {
  const r = await api(P("compare?name=" + encodeURIComponent(version.name)));
  const pdf = el("button", { type: "button", className: "primary", textContent: t("changesPdf"), hidden: !r.pdf || !r.changes.length });
  pdf.onclick = guard(async () => {
    const page = window.open("", "_blank"); // opened now, or the browser blocks it
    pdf.disabled = true; pdf.textContent = t("working");
    try {
      const b = await post(P("changes-pdf"), { name: version.name });
      if (!b.made) throw new Error(b.issues[0]?.message || "PDF?");
      const url = `/raw/${encodeURIComponent(S.name)}/build/changes.pdf?v=${Date.now()}`;
      if (page) page.location = url; else location.href = url;
    } catch (e) { page?.close(); throw e; } finally { pdf.disabled = false; pdf.textContent = t("changesPdf"); }
  });
  await show(`${t("changedSince")} ${version.when} ${version.label}`, r.changes.length ? [
    el("p", {}, `${r.added} ${t("wordsAdded")}, ${r.removed} ${t("wordsRemoved")}.  `, pdf),
    ...r.changes.map((c) => el("div", { className: "change" },
      el("button", { type: "button", textContent: `${c.file}:${c.line}`, disabled: !c.exists, onclick: guard(async () => { closeDialog(); await openFile(c.file, c.line); }) }), "\n",
      ...c.parts.map(([k, x]) => (k === "same" ? x : el(k === "add" ? "ins" : "del", { textContent: x })))))]
    : el("p", { className: "muted", textContent: t("noChanges") }), true);
}
function zoom(by) { V.zoom = Math.min(4, Math.max(0.4, V.zoom * by)); store.set("zoom", V.zoom); layout(); }

async function uploadFiles(files) {
  const dir = S.files.some((f) => f.path.startsWith("figures/")) || !S.path?.includes("/") ? "figures/" : "";
  for (const f of files) {
    const path = (/\.(tex)$/i.test(f.name) ? "chapters/" : /\.(bib|cls|sty|bst)$/i.test(f.name) ? "" : dir || "figures/") + f.name;
    const url = P("upload?path=" + encodeURIComponent(path));
    if ((await postFile(url, f)).exists && await ask(path, el("p", { textContent: `${path} ${t("replaceAsk")}` }), t("replace"), { danger: true })) await postFile(url + "&replace=1", f);
  }
  await refresh();
  if ($("#auto").checked) build();
}
$("#upload-input").onchange = guard(async (e) => { await uploadFiles([...e.target.files]); e.target.value = ""; });
$("#tree-pane").ondragover = (e) => e.preventDefault();
$("#tree-pane").ondrop = guard(async (e) => { e.preventDefault(); await uploadFiles([...e.dataTransfer.files]); });

document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-act]"); if (b) guard(async () => actions[b.dataset.act]())();
  const i = e.target.closest("[data-ins]"); if (i) insert(i.dataset.ins);
});
$("#insert").onchange = (e) => { const k = e.target.value; e.target.value = ""; if (k) insert(k); };
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && (e.key === "s" || e.key === "Enter") && cm && !e.defaultPrevented) { e.preventDefault(); build(); }
});
document.querySelectorAll(".split").forEach((s) => (s.onpointerdown = (down) => {
  s.setPointerCapture(down.pointerId);
  const panes = $("#panes"), all = panes.getBoundingClientRect(), key = s.dataset.split;
  s.onpointermove = (e) => {
    const w = key === "tree" ? Math.max(120, Math.min(420, e.clientX - all.left)) + "px" : Math.max(20, Math.min(70, ((all.right - e.clientX) / all.width) * 100)) + "%";
    panes.style.setProperty("--" + key, w); store.set("w-" + key, w);
  };
  s.onpointerup = () => { s.onpointermove = s.onpointerup = null; cm.refresh(); layout(); };
}));
window.addEventListener("beforeunload", (e) => { if (S.dirty) e.preventDefault(); });
window.addEventListener("resize", () => { clearTimeout(V.timer); V.timer = setTimeout(() => layout(), 250); });
// pick up edits made in VS Code when coming back to this window
window.addEventListener("focus", guard(async () => {
  if (!cm || !S.path || S.dirty || !S.stamp) return;
  const path = S.path, now = await api(P("file?path=" + encodeURIComponent(path)));
  if (now.stamp !== S.stamp && !S.dirty && path === S.path) {
    const at = cm.getCursor(); cm.setValue(now.text.replace(/\r\n?/g, "\n")); cm.setCursor(at); S.stamp = now.stamp;
  }
}));

translate();
const where = /^\/edit\/([^/]+)$/.exec(location.pathname);
guard(() => (where ? openEditor(decodeURIComponent(where[1])) : home()))();
