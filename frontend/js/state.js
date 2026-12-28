// Review data exists only in this page's memory, including across history changes.
export const state = {
  health: null,
  reset() {
    Object.assign(this, {document_id: null, file: null, profile: Object.create(null),
      analysis: null, result: null, plan: null, ticks: new Set(), busy: false});
  }
};
state.reset();

// Only an opaque, non-authorising ID survives reload in the current tab.
const key = "ctc.active";
export function remember(id) {
  try {
    if (id) sessionStorage.setItem(key, id);
    else sessionStorage.removeItem(key);
  } catch { /* Storage disabled. Continue with page memory only. */ }
}

export function activeId() {
  try {
    const id = sessionStorage.getItem(key);
    return /^doc_[0-9a-f]{32}$/.test(id) ? id : null;
  } catch { return null; }
}
