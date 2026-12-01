document.addEventListener("DOMContentLoaded", () => {
  const views = [...document.querySelectorAll(".view")];
  const navLinks = [...document.querySelectorAll("[data-view]")];
  const crumb = document.querySelector("#current-crumb");

  function showView(name, updateHistory = true) {
    const target = document.querySelector(`#view-${name}`) ? name : "inicio";
    views.forEach((view) => view.classList.toggle("is-visible", view.id === `view-${target}`));
    document.querySelectorAll(".main-nav .nav-link").forEach((link) => {
      link.classList.toggle("is-active", link.dataset.view === target);
    });
    if (crumb) crumb.textContent = document.querySelector(`#view-${target}`).dataset.title;
    if (updateHistory) history.replaceState(null, "", `#${target}`);
  }

  navLinks.forEach((link) => link.addEventListener("click", (event) => {
    const target = link.dataset.view;
    if (!target) return;
    event.preventDefault();
    showView(target);
  }));
  showView(location.hash.slice(1) || "inicio", false);

  const dialog = document.querySelector("#edit-dialog");
  const editForm = document.querySelector("#edit-tutor-form");
  document.querySelectorAll(".edit-tutor").forEach((button) => button.addEventListener("click", () => {
    editForm.action = `/tutores/${button.dataset.id}/editar`;
    document.querySelector("#edit-name").value = button.dataset.name;
    document.querySelector("#edit-cpf").value = "";
    document.querySelector("#edit-phone").value = button.dataset.phone;
    document.querySelector("#edit-email").value = button.dataset.email;
    dialog.showModal();
  }));
  document.querySelectorAll("[data-close-dialog]").forEach((button) => button.addEventListener("click", () => dialog.close()));
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });

  document.querySelectorAll("#tutor-cpf, #edit-cpf").forEach((input) => input.addEventListener("input", () => {
    const digits = input.value.replace(/\D/g, "").slice(0, 11);
    input.value = digits.replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d)/, "$1.$2").replace(/(\d{3})(\d{1,2})$/, "$1-$2");
  }));

  document.querySelectorAll(".date-update input[type='datetime-local']").forEach((input) => {
    const row = input.closest("tr");
    const match = row?.querySelector(".date-cell")?.textContent.trim().match(/(\d{2})\/(\d{2})\/(\d{4}) · (\d{2}):(\d{2})/);
    if (match) input.value = `${match[3]}-${match[2]}-${match[1]}T${match[4]}:${match[5]}`;
  });
});