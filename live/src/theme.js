const key = "traffic-watch-theme";
const choices = ["system", "light", "dark"];

export function applyTheme(root, selection, storage) {
  const theme = choices.includes(selection) ? selection : "system";
  if (theme === "system") delete root.dataset.theme;
  else root.dataset.theme = theme;
  try {
    storage?.setItem(key, theme);
  } catch {
    /* Preference remains active for this page. */
  }
  return theme;
}

// Keep the user's preference separate from the actual palette. A change to
// "system" can move the switch without changing any of the page colors.
export function initTheme(
  root,
  buttons,
  { storage, onChange, darkPreference, reducedMotion },
) {
  const doc = root.ownerDocument;
  const resolve = (choice) =>
    choice === "system" ? (darkPreference?.matches ? "dark" : "light") : choice;
  let active;
  let generation = 0;
  let selection = root.dataset.theme ?? "system";
  function update(choice, initial = false) {
    const palette = resolve(choice);
    if (
      !initial &&
      choice === selection &&
      root.dataset.palette === palette &&
      !active
    )
      return;
    const revision = ++generation;
    active?.skipTransition();
    active = null;
    delete root.dataset.switching;
    selection = choice;
    let applied = false;
    function commit() {
      // Browsers still run the update callback for skipped transitions.
      if (revision !== generation || applied) return;
      applied = true;
      const theme = applyTheme(root, choice, storage);
      root.dataset.palette = palette;
      for (const button of buttons)
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.themeChoice === theme),
        );
      onChange(palette);
    }
    if (
      initial ||
      root.dataset.palette === palette ||
      reducedMotion?.matches ||
      doc?.hidden ||
      !doc?.startViewTransition
    ) {
      commit();
      return;
    }
    root.dataset.switching = "";
    function finish() {
      if (revision !== generation) return;
      active = null;
      delete root.dataset.switching;
      if (!applied) commit();
    }
    try {
      active = doc.startViewTransition(commit);
      active.finished.then(finish, finish);
    } catch {
      finish();
    }
  }
  for (const button of buttons)
    button.addEventListener("click", () => update(button.dataset.themeChoice));
  darkPreference?.addEventListener?.("change", () => {
    if (selection === "system") update(selection);
  });
  reducedMotion?.addEventListener?.("change", () => {
    if (reducedMotion.matches) active?.skipTransition();
  });
  update(selection, true);
}
