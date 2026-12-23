"use strict";

const form = document.querySelector("[data-fraud-form]");
const context = JSON.parse(form.querySelector("[data-form-context]").textContent);

function selectedValues(name) {
  const controls = Array.from(form.elements).filter((control) => control.name === name);
  if (controls.length) {
    return controls.filter((control) => !control.disabled &&
      (!["radio", "checkbox"].includes(control.type) || control.checked))
      .map((control) => control.value);
  }
  const value = context[name]?.value;
  return Array.isArray(value) ? value : [value];
}

function updateFields() {
  // Multiple passes resolve dependencies on a parent that was just enabled/disabled.
  for (let pass = 0; pass < 3; pass += 1) {
    for (const region of form.querySelectorAll("[data-conditions]")) {
      const conditions = JSON.parse(region.dataset.conditions);
      const active = conditions.every(([name, ...values]) => selectedValues(name).some((value) => values.includes(value)));
      region.hidden = !active;
      for (const control of region.querySelectorAll("input")) {
        control.disabled = !active;
        control.required = active && control.hasAttribute("data-required");
      }
    }
  }
  const note = document.querySelector("[data-role-note]");
  const role = selectedValues("case_role")[0];
  note.hidden = !role || role === "1";
}

form.addEventListener("change", (event) => {
  const input = event.target;
  if (input.type === "checkbox" && input.checked) {
    for (const choice of input.closest("[data-choices]").querySelectorAll("input:checked")) {
      if (choice !== input && (input.hasAttribute("data-exclusive") || choice.hasAttribute("data-exclusive"))) {
        choice.checked = false;
      }
    }
  }
  updateFields();
});

form.addEventListener("invalid", (event) => {
  const details = event.target.closest("details");
  if (details) details.open = true;
}, true);
updateFields();
window.addEventListener("pageshow", updateFields);
const firstError = form.querySelector('[aria-invalid="true"]');
if (firstError) firstError.focus();
