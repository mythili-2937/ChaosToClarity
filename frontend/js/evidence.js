import { request } from "./api.js";
import { state } from "./state.js";

function node(parent, tag, value = "", cls = "") {
  const el = document.createElement(tag);
  el.textContent = value;
  el.className = cls;
  parent.append(el);
  return el;
}

function button(parent, text, fn) {
  const el = node(parent, "button", text, "pill");
  el.type = "button";
  el.onclick = fn;
  return el;
}

function locationLabel(e) {
  return e.page_number ? "Page " + e.page_number : "Paragraph " + e.paragraph_number;
}

export function showSource(parent, analysis, id, docUrl) {
  const source = analysis.evidence.find(e => e.id === id);
  if (!source) return;
  const box = node(parent, "blockquote");
  node(box, "p", source.verified ? source.original_text : "Unconfirmed quotation. Check the original document.");
  button(box, "View " + locationLabel(source).toLowerCase() + " ↗", () => openViewer(id, docUrl));
}

export function openViewer(id, docUrl) {
  const data = state.analysis;
  if (!data?.evidence.length) return;
  const pdf = state.file.file_type === "pdf";
  const dialog = node(document.body, "dialog", "", "viewer");
  dialog.setAttribute("aria-labelledby", "viewer-title");
  const header = node(dialog, "div", "", "viewer-head");
  node(header, "h2", "Evidence viewer", "").id = "viewer-title";
  button(header, "Close ×", () => dialog.close()).autofocus = true;
  const body = node(dialog, "div", "", "split-view");
  const pane = node(body, "section", "", "document-pane");
  const tools = node(pane, "div", "", "viewer-tools");
  const prev = button(tools, "Previous", () => load(number - 1));
  const position = node(tools, "strong");
  const next = button(tools, "Next", () => load(number + 1));
  const page = node(pane, "div", "", "source-page");
  page.tabIndex = 0;
  const side = node(body, "section", "", "source-info");
  const label = node(side, "label", "Source reference", "kicker");
  const choices = node(side, "select");
  label.htmlFor = choices.id = "citation";
  for (const e of data.evidence) choices.add(new Option(locationLabel(e) + " · " + e.id, e.id));
  const insight = node(side, "div", "", "insight");
  const jump = button(side, "Return to citation", () => select(choices.value));
  const link = node(side, "a", pdf ? "Open PDF ↗" : "Download DOCX ↓", "link");
  link.target = "_blank";
  link.rel = "noopener";
  let number, citation, version = 0, layout = false;
  const mode = pdf ? button(tools, "Original layout", () => {
    layout = !layout;
    mode.textContent = layout ? "Highlighted text" : "Original layout";
    load(number);
  }) : null;

  function select(value) {
    citation = data.evidence.find(e => e.id === value) || data.evidence[0];
    choices.value = citation.id;
    insight.replaceChildren();
    const items = [...data.requirements, ...data.risks, ...data.hidden_conditions, ...data.deadlines,
      ...data.required_documents, ...(state.plan?.actions || [])];
    const related = items.filter(item => item.evidence_ids.includes(citation.id));
    for (const text of new Set(related.map(item => item.title || item.description || item.explanation || item.text))) {
      node(insight, "h3", text);
    }
    node(insight, "strong", citation.verified ? "Matched quotation" : "Needs verification");
    node(insight, "blockquote", citation.verified ? citation.original_text :
      "The proposed quote could not be confirmed. Read the original wording.");
    load(citation.page_number || citation.paragraph_number);
    side.scrollTop = 0;
  }

  async function load(n) {
    const token = ++version;
    number = n;
    prev.disabled = next.disabled = true;
    jump.hidden = n === (citation.page_number || citation.paragraph_number);
    link.href = docUrl + (pdf ? "#page=" + n : "");
    page.textContent = "Loading source…";
    position.textContent = "";
    try {
      const part = await request("/documents/" + data.document_id + "/preview?source=" + n);
      if (!dialog.open || token !== version) return;
      prev.disabled = n <= 1;
      next.disabled = n >= part.total;
      position.textContent = (pdf ? "Page " : "Paragraph ") + n + " of " + part.total;
      page.replaceChildren();
      if (layout) {
        const frame = node(page, "iframe");
        frame.title = "Original PDF page " + n;
        frame.src = link.href;
        return;
      }
      const quote = citation.original_text;
      const index = citation.verified && jump.hidden && quote ? part.text.indexOf(quote) : -1;
      if (index < 0) page.textContent = part.text || "No readable text here.";
      else {
        page.append(document.createTextNode(part.text.slice(0, index)));
        const mark = node(page, "mark", quote);
        page.append(document.createTextNode(part.text.slice(index + quote.length)));
        page.scrollTop = mark.offsetTop - page.clientHeight / 3;
      }
    } catch {
      if (token !== version) return;
      page.textContent = "Source unavailable. The session may have expired. ";
      button(page, "Retry", () => load(n));
    }
  }
  choices.onchange = () => select(choices.value);
  dialog.onclose = () => dialog.remove();
  dialog.showModal();
  select(id);
}
