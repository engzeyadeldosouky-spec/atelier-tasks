/* Sign-in and registration screen. */
(function () {
  "use strict";

  const { el } = window.Ui;

  const COPY = {
    login: {
      title: "Welcome back",
      lede: "Sign in to return to your task ledger.",
    },
    register: {
      title: "Begin your ledger",
      lede: "One account, one private ledger of work.",
    },
  };

  const formLogin = document.getElementById("form-login");
  const formRegister = document.getElementById("form-register");
  const tabLogin = document.getElementById("tab-login");
  const tabRegister = document.getElementById("tab-register");
  const titleNode = document.getElementById("form-title");
  const ledeNode = document.getElementById("form-lede");

  function setMode(mode) {
    const isLogin = mode === "login";
    formLogin.hidden = !isLogin;
    formRegister.hidden = isLogin;
    tabLogin.classList.toggle("is-active", isLogin);
    tabRegister.classList.toggle("is-active", !isLogin);
    tabLogin.setAttribute("aria-selected", String(isLogin));
    tabRegister.setAttribute("aria-selected", String(!isLogin));
    titleNode.textContent = COPY[mode].title;
    ledeNode.textContent = COPY[mode].lede;
    window.Ui.clearFormErrors(formLogin);
    window.Ui.clearFormErrors(formRegister);
    const firstField = (isLogin ? formLogin : formRegister).querySelector(".field__input");
    if (firstField) firstField.focus({ preventScroll: true });
  }

  tabLogin.addEventListener("click", () => setMode("login"));
  tabRegister.addEventListener("click", () => setMode("register"));

  function setBusy(button, busy, label) {
    button.disabled = busy;
    const span = button.querySelector("span");
    if (!span) return;
    if (busy) {
      span.dataset.label = span.textContent;
      span.textContent = label;
    } else if (span.dataset.label) {
      span.textContent = span.dataset.label;
    }
  }

  function applyFieldErrors(form, fieldErrors) {
    Object.entries(fieldErrors || {}).forEach(([field, message]) => {
      const input = form.querySelector(`[name="${field}"]`);
      window.Ui.setFieldError(input, message);
    });
  }

  async function handleLogin(event) {
    event.preventDefault();
    const form = formLogin;
    window.Ui.clearFormErrors(form);
    const email = form.email.value.trim();
    const password = form.password.value;
    const button = document.getElementById("login-submit");

    let valid = true;
    if (!/^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(email)) {
      window.Ui.setFieldError(form.email, "Enter a valid email address.");
      valid = false;
    }
    if (!password) {
      window.Ui.setFieldError(form.password, "Enter your password.");
      valid = false;
    }
    if (!valid) return;

    setBusy(button, true, "Signing in…");
    try {
      const result = await window.Api.login({ email, password });
      window.Api.session.save(result.token, result.user);
      window.location.assign("/dashboard");
    } catch (error) {
      applyFieldErrors(form, error.fieldErrors);
      window.Ui.showFormError(form, error.message);
      setBusy(button, false);
    }
  }

  async function handleRegister(event) {
    event.preventDefault();
    const form = formRegister;
    window.Ui.clearFormErrors(form);
    const name = form.name.value.trim();
    const email = form.email.value.trim();
    const password = form.password.value;
    const button = document.getElementById("register-submit");

    let valid = true;
    if (name.replace(/\s+/g, " ").length < 2) {
      window.Ui.setFieldError(form.name, "Enter your name.");
      valid = false;
    }
    if (!/^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(email)) {
      window.Ui.setFieldError(form.email, "Enter a valid email address.");
      valid = false;
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      window.Ui.setFieldError(
        form.password,
        "Use at least 8 characters, including one letter and one number."
      );
      valid = false;
    }
    if (!valid) return;

    setBusy(button, true, "Creating…");
    try {
      const result = await window.Api.register({ name, email, password });
      window.Api.session.save(result.token, result.user);
      window.location.assign("/dashboard");
    } catch (error) {
      applyFieldErrors(form, error.fieldErrors);
      window.Ui.showFormError(form, error.message);
      setBusy(button, false);
    }
  }

  formLogin.addEventListener("submit", handleLogin);
  formRegister.addEventListener("submit", handleRegister);

  // Live-clear a field's error once the person starts fixing it.
  document.querySelectorAll(".field__input").forEach((input) => {
    input.addEventListener("input", () => window.Ui.setFieldError(input, ""));
  });

  (async function init() {
    const params = new URLSearchParams(window.location.search);
    if (params.get("expired") === "1") {
      window.Ui.toast("Your session has expired. Please sign in again.", "error");
    }
    if (window.Api.session.token) {
      try {
        await window.Api.me();
        window.location.replace("/dashboard");
        return;
      } catch (error) {
        window.Api.session.clear();
      }
    }
    document.getElementById("login-email").focus({ preventScroll: true });
  })();

  // Exported for the console-free debugging of the demo flow in tests.
  window.__loginScreen = { setMode, el };
})();
