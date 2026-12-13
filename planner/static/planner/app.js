(() => {
  const menuButton = document.querySelector("[data-menu-toggle]");
  const sidebar = document.querySelector("[data-sidebar]");
  const backdrop = document.querySelector("[data-mobile-backdrop]");

  const setMenuOpen = (open) => {
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle("open", open);
    backdrop.classList.toggle("open", open);
    if (menuButton) menuButton.setAttribute("aria-expanded", String(open));
  };

  if (menuButton) {
    menuButton.addEventListener("click", () => {
      setMenuOpen(!sidebar.classList.contains("open"));
    });
  }
  if (backdrop) backdrop.addEventListener("click", () => setMenuOpen(false));

  const overlay = document.querySelector("[data-session-dialog]");
  if (!overlay) return;
  const actionForm = overlay.querySelector("[data-session-action]");
  const title = overlay.querySelector("[data-dialog-title]");
  const subtitle = overlay.querySelector("[data-dialog-subtitle]");
  const statusInput = overlay.querySelector("[name='status']");
  const minutesInput = overlay.querySelector("[name='actual_minutes']");
  const partialFields = overlay.querySelector("[data-partial-fields]");
  let returnFocus = null;

  const closeDialog = () => {
    overlay.classList.remove("open");
    overlay.setAttribute("aria-hidden", "true");
    if (returnFocus) returnFocus.focus();
  };

  document.querySelectorAll("[data-session-open]").forEach((button) => {
    button.addEventListener("click", () => {
      returnFocus = button;
      title.textContent = button.dataset.taskTitle;
      subtitle.textContent = `${button.dataset.courseName} · ${button.dataset.timeLabel}`;
      actionForm.action = button.dataset.statusUrl;
      statusInput.value = "";
      minutesInput.value = "";
      partialFields.hidden = true;
      overlay.classList.add("open");
      overlay.setAttribute("aria-hidden", "false");
      overlay.querySelector("[data-dialog-close]").focus();
    });
  });

  overlay.querySelectorAll("[data-status-choice]").forEach((button) => {
    button.addEventListener("click", () => {
      statusInput.value = button.dataset.statusChoice;
      if (button.dataset.statusChoice === "partial") {
        partialFields.hidden = false;
        minutesInput.focus();
        return;
      }
      actionForm.requestSubmit();
    });
  });

  overlay.querySelector("[data-dialog-close]").addEventListener("click", closeDialog);
  overlay.addEventListener("click", (event) => {
    if (event.target === overlay) closeDialog();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && overlay.classList.contains("open")) closeDialog();
  });
})();
