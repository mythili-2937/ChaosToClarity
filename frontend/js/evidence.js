export function showSource(parent, analysis, id, docUrl) {
  const source = analysis.evidence.find(e => e.id === id);
  const box = document.createElement("blockquote");
  parent.append(box);
  if (!source?.verified) {
    box.textContent = "Unconfirmed quotation. Check the original document.";
    return;
  }
  const link = document.createElement("a");
  link.href = docUrl + (source.page_number ? "#page=" + source.page_number : "");
  link.textContent = source.page_number ? "Page " + source.page_number :
    "Paragraph " + source.paragraph_number + " · download DOCX";
  link.target = "_blank";
  link.rel = "noopener";
  box.append(link, document.createTextNode(" — " + source.original_text));
}
