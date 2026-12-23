const form = document.querySelector("[data-questionnaire]");

function updateFields() {
  for (const wrapper of form.querySelectorAll("[data-other]")) {
    const active = wrapper.closest("[data-choices]").querySelector("[data-other-choice]:checked") !== null;
    const input = wrapper.querySelector("input");
    input.disabled = !active;
    input.required = active;
  }

  for (const wrapper of form.querySelectorAll("[data-depends]")) {
    const selection = form.querySelector(`[name="${wrapper.dataset.depends}"]:checked`);
    const active = wrapper.dataset.values.split(" ").includes(selection?.value);
    wrapper.hidden = !active;
    wrapper.querySelector("input").disabled = !active;
  }
}

form.addEventListener("change", (event) => {
  const input = event.target;
  if (input.type === "checkbox" && input.checked) {
    const group = input.closest("[data-choices]");
    for (const choice of group.querySelectorAll("input[type=checkbox]:checked")) {
      if (choice !== input && (input.hasAttribute("data-exclusive") || choice.hasAttribute("data-exclusive"))) {
        choice.checked = false;
      }
    }
  }
  updateFields();
});

updateFields();
window.addEventListener("pageshow", updateFields);
