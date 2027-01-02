// Avoid restoring old form values or analysis pages from browser history.
window.addEventListener("pageshow", event => {
  if (event.persisted || performance.getEntriesByType("navigation")[0]?.type === "back_forward") {
    window.location.replace("/");
  }
});
