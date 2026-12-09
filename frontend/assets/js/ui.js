/* Small shared UI helpers: element building, toasts, dates, validation display. */
(function () {
  "use strict";

  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  function el(tag, attributes = {}, children = []) {
    const node = document.createElement(tag);
    Object.entries(attributes).forEach(([key, value]) => {
      if (value === undefined || value === null || value === false) return;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on") && typeof value === "function") {
        node.addEventListener(key.slice(2).toLowerCase(), value);
      } else if (key === "dataset") {
        Object.entries(value).forEach(([dataKey, dataValue]) => {
          node.dataset[dataKey] = dataValue;
        });
      } else node.setAttribute(key, value === true ? "" : String(value));
    });
    (Array.isArray(children) ? children : [children]).forEach((child) => {
      if (child === null || child === undefined || child === false) return;
      node.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    });
    return node;
  }

  function svg(paths, viewBox = "0 0 24 24") {
    const NS = "http://www.w3.org/2000/svg";
    const node = document.createElementNS(NS, "svg");
    node.setAttribute("viewBox", viewBox);
    node.setAttribute("aria-hidden", "true");
    paths.forEach((d) => {
      const path = document.createElementNS(NS, "path");
      path.setAttribute("d", d);
      node.appendChild(path);
    });
    return node;
  }

  function toast(message, type = "info") {
    const stack = document.getElementById("toast-stack");
    if (!stack) return;
    const item = el("div", { class: `toast${type === "error" ? " toast--error" : ""}`, text: message });
    stack.appendChild(item);
    window.setTimeout(() => {
      item.classList.add("is-leaving");
      window.setTimeout(() => item.remove(), 260);
    }, 3200);
  }

  /** "2026-12-12" -> "12 Dec 2026" */
  function formatDate(value) {
    if (!value) return "";
    const [year, month, day] = value.split("-").map(Number);
    if (!year || !month || !day) return value;
    return `${day} ${MONTHS[month - 1]} ${year}`;
  }

  function todayLabel(date = new Date()) {
    return date.toLocaleDateString("en-GB", {
      weekday: "long",
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  }

  function todayISO(date = new Date()) {
    const local = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
    return local.toISOString().slice(0, 10);
  }

  function initials(name) {
    return (name || "")
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
  }

  function debounce(fn, wait = 250) {
    let timer = null;
    return (...args) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => fn(...args), wait);
    };
  }

  function setFieldError(input, message) {
    if (!input) return;
    const holder = document.querySelector(`[data-error-for="${input.id}"]`);
    if (holder) holder.textContent = message || "";
    input.classList.toggle("is-invalid", Boolean(message));
  }

  function clearFormErrors(form) {
    if (!form) return;
    form.querySelectorAll("[data-error-for]").forEach((node) => {
      node.textContent = "";
    });
    form.querySelectorAll(".is-invalid").forEach((node) => node.classList.remove("is-invalid"));
    const banner = form.querySelector(".form__error");
    if (banner) {
      banner.hidden = true;
      banner.textContent = "";
    }
  }

  function showFormError(form, message) {
    const banner = form && form.querySelector(".form__error");
    if (!banner) return;
    banner.textContent = message;
    banner.hidden = false;
  }

  window.Ui = {
    el,
    svg,
    toast,
    formatDate,
    todayLabel,
    todayISO,
    initials,
    debounce,
    setFieldError,
    clearFormErrors,
    showFormError,
  };
})();
