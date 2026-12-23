"use strict";

for (const button of document.querySelectorAll("[data-password]")) {
  const input = document.getElementById(button.dataset.password);
  let restoreFocus = false;
  button.addEventListener("pointerdown", () => { restoreFocus = document.activeElement === input; });
  button.addEventListener("keydown", () => { restoreFocus = false; });
  button.addEventListener("click", () => {
    const start = input.selectionStart, end = input.selectionEnd, direction = input.selectionDirection;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", `${button.dataset.passwordLabel || "비밀번호"} ${show ? "숨기기" : "표시"}`);
    if (restoreFocus) input.focus({preventScroll:true});
    input.setSelectionRange(start, end, direction);
    restoreFocus = false;
  });
}

for (const form of document.querySelectorAll("[data-auth-form]")) {
  let submitted = !!form.querySelector("[data-server-error]");
  const errorFor = (name) => form.querySelector(`[data-error-for="${name}"]`);
  const inputsFor = (name) => Array.from(form.elements).filter((input) => input.name === name && input.tagName === "INPUT");
  const names = Array.from(new Set(Array.from(form.elements).filter(input => input.tagName === "INPUT" && input.type !== "hidden" && input.name !== "remember").map(input => input.name)));
  const announcer = document.createElement("p");
  announcer.className = "visually-hidden";
  announcer.setAttribute("aria-live", "polite");
  announcer.setAttribute("aria-atomic", "true");
  form.append(announcer);
  let announcement;
  function setError(name, message, announce = false) {
    const region = errorFor(name);
    if (!region) return;
    const text = region.querySelector("[data-error-text]");
    const changed = text.textContent !== message || region.hidden === !!message;
    if (changed) text.textContent = message;
    region.hidden = !message;
    region.removeAttribute("data-server-error");
    for (const input of inputsFor(name)) {
      input.setAttribute("aria-invalid", String(!!message));
      input.setCustomValidity(message);
      if (message) input.setAttribute("aria-describedby", region.id);
      else input.removeAttribute("aria-describedby");
    }
    if (announce && changed) {
      clearTimeout(announcement);
      announcement = setTimeout(() => { announcer.textContent = message ? `오류: ${message}` : ""; }, 350);
    }
  }
  function messageFor(name, phase = "submit") {
    const input = inputsFor(name)[0];
    if (!input) return "";
    const value = name === "email" || (name === "username" && form.dataset.authForm !== "register") ? input.value.trim() : input.value;
    if (name === "username") {
      const maximum = Number(input.dataset.usernameMax || 20);
      if (value.length > maximum) return `아이디는 최대 ${maximum}자까지 입력할 수 있습니다.`;
      if (!submitted && phase !== "submit" && value.length < 4) return "";
      if (!value) return "아이디를 입력해 주세요.";
      if (value.length < 4) return "아이디는 4자 이상 입력해 주세요.";
      if (!/^[A-Za-z0-9_]+$/u.test(value)) return phase === "input" && !submitted ? "" : "영문·숫자·밑줄만 사용할 수 있습니다.";
    } else if (name === "password") {
      if (!value) return phase === "submit" || submitted ? "비밀번호를 입력해 주세요." : "";
      if (Array.from(value).length > 128) return "비밀번호는 128자 이하로 입력해 주세요.";
      if (input.hasAttribute("data-new-password")) {
        const kinds = [/[A-Za-z]/u.test(value), /[0-9]/u.test(value), /[\p{P}\p{S}]/u.test(value)].filter(Boolean).length;
        if (Array.from(value).length < 12 || kinds < 2) return input.dataset.passwordRule;
      }
    } else if (name === "confirmation") {
      if (!value) return phase === "submit" || submitted ? "비밀번호 확인을 입력해 주세요." : "";
      if (value !== form.elements.password.value) return "비밀번호가 일치하지 않습니다.";
    } else if (name === "email") {
      if (!value) return phase === "submit" || submitted ? "이메일을 입력해 주세요." : "";
      if (value.length > 254 || !/^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$/u.test(value)) return "이메일 주소 형식을 확인해 주세요.";
    } else if (name === "design" && !inputsFor(name).some(control => control.checked)) {
      return phase === "submit" || submitted ? "성별을 선택해 주세요." : "";
    }
    return "";
  }
  form.addEventListener("input", (event) => {
    const name = event.target.name;
    if (!names.includes(name)) return;
    if (form.dataset.authForm === "login" && ["username", "password"].includes(name) && errorFor("password")?.hasAttribute("data-server-error")) setError("password", "");
    if (name === "username") {
      const status = document.getElementById("username-status");
      if (status) { status.hidden = true; status.textContent = ""; }
    }
    const live = ["username", "password", "confirmation"].includes(name) || submitted || !errorFor(name)?.hidden;
    if (live) setError(name, messageFor(name, "input"), true);
    if (name === "password" && form.elements.confirmation?.value) setError("confirmation", messageFor("confirmation", "input"), true);
  });
  form.addEventListener("change", (event) => {
    if (event.target.name === "design") setError("design", messageFor("design", "change"), true);
  });
  form.addEventListener("focusout", (event) => {
    if (!names.includes(event.target.name) || event.relatedTarget?.tagName === "BUTTON" || errorFor(event.target.name)?.hasAttribute("data-server-error")) return;
    setError(event.target.name, messageFor(event.target.name, "blur"), true);
  });
  form.addEventListener("submit", (event) => {
    submitted = true;
    let first;
    for (const name of names) {
      const message = messageFor(name);
      setError(name, message);
      if (message && !first) first = inputsFor(name)[0];
    }
    if (first) { event.preventDefault(); first.focus(); }
  });

  const check = form.querySelector("#check-username");
  if (check) {
    const username = form.elements.username;
    const status = document.getElementById("username-status");
    check.addEventListener("click", async () => {
      const message = messageFor("username");
      setError("username", message);
      if (message) { username.focus(); return; }
      const checked = username.value;
      check.disabled = true; status.hidden = false; status.textContent = "확인 중…";
      try {
        const response = await fetch(check.dataset.url, {method:"POST", body:new URLSearchParams({username:checked,csrf_token:form.elements.csrf_token.value})});
        const result = await response.json();
        if (username.value !== checked) return;
        if (!response.ok || !result.available) { status.hidden = true; setError("username", result.message, true); }
        else { setError("username", ""); status.hidden = false; status.textContent = result.message; }
      } catch {
        if (username.value === checked) { status.hidden = true; setError("username", "확인할 수 없습니다. 잠시 후 다시 시도해 주세요.", true); }
      } finally { check.disabled = false; }
    });
  }
  const firstServerError = form.querySelector("input[aria-invalid=true]");
  if (firstServerError) firstServerError.focus();
}

const emailLinkForm = document.querySelector("[data-email-link]");
if (emailLinkForm) {
  const tokenInput = emailLinkForm.elements.token;
  const fragment = window.location.hash.slice(1);
  if (fragment) window.history.replaceState(null, "", window.location.pathname);
  const token = fragment || tokenInput.value;
  if (/^[A-Za-z0-9_-]{43}$/.test(token)) {
    tokenInput.value = token;
    emailLinkForm.querySelector("[type=submit], .auth-primary").disabled = false;
  } else { emailLinkForm.querySelector("[data-link-error]").hidden = false; }
}

