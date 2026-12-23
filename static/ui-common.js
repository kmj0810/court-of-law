"use strict";

const surveyForm = document.querySelector("form[data-fraud-form],form[data-theft-form],form[data-assault-form],form[data-injury-form],form[data-intimidation-form],form[data-defamation-form],form[data-questionnaire]");
if (surveyForm) {
  function serialize(pairs) {
    return JSON.stringify(pairs.sort(([a, av], [b, bv]) => a.localeCompare(b) || av.localeCompare(bv)));
  }
  function answers() {
    return serialize(Array.from(new FormData(surveyForm)).filter(([key]) => key !== "csrf_token"));
  }
  const savedElement = document.getElementById("survey-saved-answers");
  function savedBaseline() {
    const saved = JSON.parse(savedElement.textContent);
    const pairs = [];
    const names = new Set();
    for (const input of surveyForm.elements) {
      if (!input.name || input.name === "csrf_token" || input.disabled || input.tagName === "BUTTON" || names.has(input.name)) continue;
      names.add(input.name);
      const value = saved[input.name]?.value;
      if (["checkbox", "radio"].includes(input.type)) {
        const values = Array.isArray(value) ? value : value ? [value] : [];
        for (const item of values) pairs.push([input.name, String(item)]);
      } else { pairs.push([input.name, String(value ?? "")]); }
    }
    return serialize(pairs);
  }
  // A failed POST renders attempted values, not a successfully saved baseline.
  const baseline = savedElement ? savedBaseline() : answers();
  let leaving = false;
  let watching = false;
  const dirty = () => answers() !== baseline;
  function warn(event) {
    if (!leaving && dirty()) { event.preventDefault(); event.returnValue = ""; }
  }
  function watch() {
    const needed = !leaving && dirty();
    if (needed && !watching) window.addEventListener("beforeunload", warn);
    if (!needed && watching) window.removeEventListener("beforeunload", warn);
    watching = needed;
  }
  watch();
  surveyForm.addEventListener("input", watch);
  surveyForm.addEventListener("change", watch);
  window.addEventListener("pageshow", () => { leaving = false; watch(); });
  surveyForm.addEventListener("submit", (event) => {
    queueMicrotask(() => { if (!event.defaultPrevented) { leaving = true; watch(); } });
  });
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a.brand-home");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0 || !dirty()) return;
    if (!window.confirm("저장하지 않은 답변이 있습니다. 저장하지 않고 이용 방법 선택 화면으로 이동할까요?")) {
      event.preventDefault();
    } else { leaving = true; watch(); }
  });
}

// One compact account disclosure; native popover provides light dismiss and Escape.
const accountToggle = document.querySelector('.account-toggle');
const accountDropdown = document.getElementById('account-dropdown');
if (accountToggle && accountDropdown) {
  const nativePopover = 'popover' in HTMLElement.prototype;
  function positionAccountDropdown() {
    if (CSS.supports('position-area', 'block-end')) return;
    const rect = accountToggle.getBoundingClientRect();
    accountDropdown.style.position = 'fixed';
    accountDropdown.style.top = `${rect.bottom + 5}px`;
    accountDropdown.style.left = `${Math.max(8, Math.min(rect.right - accountDropdown.offsetWidth, innerWidth - accountDropdown.offsetWidth - 8))}px`;
  }
  if (nativePopover) {
    accountDropdown.addEventListener('toggle', event => {
      accountToggle.setAttribute('aria-expanded', String(event.newState === 'open'));
      if (event.newState === 'open') positionAccountDropdown();
    });
  } else {
    accountDropdown.removeAttribute('popover');
    accountDropdown.hidden = true;
    function closeAccountDropdown() { accountDropdown.hidden = true; accountToggle.setAttribute('aria-expanded', 'false'); }
    accountToggle.addEventListener('click', () => {
      accountDropdown.hidden = !accountDropdown.hidden;
      accountToggle.setAttribute('aria-expanded', String(!accountDropdown.hidden));
      if (!accountDropdown.hidden) positionAccountDropdown();
    });
    document.addEventListener('click', event => { if (!event.target.closest('.account-nav')) closeAccountDropdown(); });
    document.addEventListener('keydown', event => { if (event.key === 'Escape' && !accountDropdown.hidden) { closeAccountDropdown(); accountToggle.focus(); } });
  }
}

if (surveyForm) {
  let surveySubmitted = false;
  const sections = [...surveyForm.querySelectorAll('.case-question')];
  function sectionErrors(section) {
    const controls = [...section.querySelectorAll('input,select,textarea')].filter(input => !input.disabled);
    if (!controls.length || section.closest('[hidden]')) return [];
    const choices = controls.filter(input => ['radio','checkbox'].includes(input.type));
    if (section.hasAttribute('data-answer-required') && choices.length && !choices.some(input => input.checked)) return choices;
    return controls.filter(input => input.willValidate && !input.validity.valid);
  }
  function refreshSection(section) {
    const invalid = sectionErrors(section);
    let message = section.querySelector('[data-survey-error]');
    section.classList.toggle('is-unanswered', !!invalid.length);
    if (!message && invalid.length) {
      message = document.createElement('p');
      message.className = 'survey-inline-error';
      message.dataset.surveyError = '';
      message.id = `survey-error-${sections.indexOf(section)}`;
      message.setAttribute('role', 'alert');
      (section.querySelector('.case-fields') || section).append(message);
    }
    if (message) {
      message.hidden = !invalid.length;
      message.textContent = invalid.some(input => input.validity.valueMissing) || (invalid.length && invalid.every(input => ['checkbox','radio'].includes(input.type))) ? '답변을 선택해 주세요.' : '입력한 값의 형식과 범위를 확인해 주세요.';
    }
    for (const input of section.querySelectorAll('input,select,textarea')) {
      const described = new Set((input.getAttribute('aria-describedby') || '').split(' ').filter(Boolean));
      if (message) described.delete(message.id);
      if (invalid.includes(input)) {
        input.setAttribute('aria-invalid','true');
        described.add(message.id);
      } else input.removeAttribute('aria-invalid');
      if (described.size) input.setAttribute('aria-describedby',[...described].join(' '));
      else input.removeAttribute('aria-describedby');
    }
    return invalid;
  }
  surveyForm.addEventListener('submit', event => {
    if (event.submitter?.formNoValidate) return;
    surveySubmitted = true;
    const failed = sections.map(section => [section, refreshSection(section)]).filter(([,inputs]) => inputs.length);
    if (!failed.length) return;
    event.preventDefault();
    const [first, inputs] = failed[0];
    const details = first.closest('details');
    if (details) details.open = true;
    inputs[0].focus({preventScroll:true});
    first.scrollIntoView({block:'start',behavior:'instant'});
  });
  function recheckSurvey(event) {
    if (!surveySubmitted) return;
    for (const section of sections) refreshSection(section);
    const section = event.target.closest('.case-question');
    if (section && !sectionErrors(section).length) for (const error of section.querySelectorAll('.case-field-error:not([data-survey-error])')) error.hidden = true;
  }
  surveyForm.addEventListener('change', recheckSurvey);
  surveyForm.addEventListener('input', recheckSurvey);
}
