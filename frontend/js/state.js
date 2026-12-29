// Review data exists only in this page's memory, including across history changes.
export const state = {
  health: null,
  reset() {
    Object.assign(this, {document_id: null, file: null, profile: Object.create(null),
      analysis: null, result: null, plan: null, ticks: new Set(), busy: false});
  }
};
state.reset();
