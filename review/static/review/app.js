const study = document.querySelector("[data-study-entry]");
if (study) {
  const key = "lept-draft-" + study.dataset.studyEntry;
  const options = study.querySelectorAll("input[name=answer]");
  for (const option of options) {
    try {
      if (sessionStorage.getItem(key) === option.value) option.checked = true;
    } catch { /* The form still saves on navigation. */ }
    option.addEventListener("change", () => {
      try { sessionStorage.setItem(key, option.value); } catch { /* Optional draft. */ }
    });
  }
  study.addEventListener("submit", () => {
    try { sessionStorage.removeItem(key); } catch { /* Optional draft. */ }
  });
}
