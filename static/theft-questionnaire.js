"use strict";

const form = document.querySelector("[data-theft-form]");
const context = JSON.parse(form.querySelector("[data-form-context]").textContent);

function selectedValues(name) {
  if (name === '$actor') return [selectedValues('t_role').includes('3') ? 'yes' : 'no'];
  if (name === '$explanation') return [selectedValues('$actor')[0] === 'yes' || ['1','2','3'].includes(selectedValues('t_source')[0]) ? 'yes' : 'no'];
  if (name === '$route') {
    const a = selectedValues('t_q6');
    if (a.includes('4') && a.includes('5')) return ['mixed'];
    if (a.includes('4')) return ['return'];
    if (a.includes('5')) return ['recover'];
    return ['none'];
  }
  if (name === '$many') {
    const q = selectedValues('t_quantity')[0];
    if (q && /^[0-9]+$/.test(q)) return [Number(q) > 1 ? 'yes' : 'no'];
    return [['3','4','5'].includes(selectedValues('t_q4')[0]) ? 'yes' : 'no'];
  }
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
  const recovered = selectedValues('$route')[0] === 'recover';
  for (const label of form.querySelectorAll('[data-duration-label]')) {
    label.textContent = recovered ? '가져간 때부터 소유자·관리자가 다시 확보한 때까지 얼마나 지났나요?' : '가져간 때부터 돌려주거나 돌려놓은 때까지 얼마나 지났나요?';
  }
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
