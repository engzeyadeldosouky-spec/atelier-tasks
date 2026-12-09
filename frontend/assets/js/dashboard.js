/* Dashboard: statistics, task list, filters and the task form. */
(function () {
  "use strict";

  const { el, svg, toast, formatDate } = window.Ui;

  const state = {
    tasks: [],
    stats: null,
    view: "all",
    search: "",
    priority: "",
    sort: "created_desc",
    editingId: null,
    pendingDeleteId: null,
    today: null,
  };

  const dom = {
    list: document.getElementById("task-list"),
    empty: document.getElementById("empty-state"),
    emptyText: document.getElementById("empty-text"),
    emptyCta: document.getElementById("empty-cta"),
    count: document.getElementById("board-count"),
    search: document.getElementById("search-input"),
    priority: document.getElementById("priority-filter"),
    sort: document.getElementById("sort-select"),
    modal: document.getElementById("task-modal"),
    form: document.getElementById("task-form"),
    modalTitle: document.getElementById("modal-title"),
    modalEyebrow: document.getElementById("modal-eyebrow"),
    submit: document.getElementById("task-submit"),
    confirm: document.getElementById("confirm-modal"),
    confirmText: document.getElementById("confirm-text"),
    confirmDelete: document.getElementById("confirm-delete"),
  };

  const CHECK_ICON = ["M4 12.5 9 17.5 20 6.5"];
  const EDIT_ICON = ["M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3Z", "M14 6.5 17.5 10"];
  const TRASH_ICON = ["M4 7h16", "M9.5 7V4.5h5V7", "M6.5 7l1 13h9l1-13", "M10.5 11v5", "M13.5 11v5"];

  const STATUS_LABEL = {
    pending: "Pending",
    in_progress: "In progress",
    completed: "Completed",
  };

  const PRIORITY_LABEL = {
    low: "Low",
    medium: "Medium",
    high: "High",
    critical: "Critical",
  };

  /* ---------------- data ---------------- */

  function currentQuery() {
    return {
      search: state.search || undefined,
      status: state.view === "all" ? undefined : state.view,
      priority: state.priority || undefined,
      sort: state.sort,
    };
  }

  async function loadTasks() {
    const result = await window.Api.listTasks(currentQuery());
    state.tasks = result.items;
    renderTasks();
  }

  async function loadStats() {
    state.stats = await window.Api.stats();
    renderStats();
  }

  async function refreshAll() {
    // Statistics first: they carry the server's date, which the rows use for "Today".
    await loadStats();
    await loadTasks();
  }

  /* ---------------- rendering ---------------- */

  function renderStats() {
    const stats = state.stats;
    if (!stats) return;
    state.today = stats.today || null;
    const values = {
      total: stats.total,
      in_progress: stats.by_status.in_progress,
      pending: stats.by_status.pending,
      completed: stats.by_status.completed,
      overdue: stats.overdue,
      due_today: stats.due_today,
      completion_rate: stats.completion_rate,
    };
    Object.entries(values).forEach(([key, value]) => {
      document.querySelectorAll(`[data-stat="${key}"]`).forEach((node) => {
        node.textContent = String(value);
      });
    });

    document.querySelectorAll("[data-count]").forEach((node) => {
      const key = node.dataset.count;
      if (key === "total") node.textContent = String(stats.total);
      else node.textContent = String(stats.by_status[key] ?? 0);
    });

    const summary = document.getElementById("sidebar-summary");
    if (!stats.total) summary.textContent = "No tasks yet";
    else {
      const parts = [];
      if (stats.due_today) parts.push(`${stats.due_today} due today`);
      if (stats.overdue) parts.push(`${stats.overdue} overdue`);
      if (!parts.length) parts.push(`${stats.by_status.completed} of ${stats.total} done`);
      summary.textContent = parts.join(" · ");
    }

    const greeting = document.getElementById("greeting");
    const user = window.Api.session.user;
    const hour = new Date().getHours();
    const partOfDay = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    const firstName = (user && user.name ? user.name.split(/\s+/)[0] : "") || "there";
    greeting.textContent = `${partOfDay}, ${firstName}. ${
      stats.total
        ? `${stats.by_status.pending + stats.by_status.in_progress} still open.`
        : "Your ledger is empty."
    }`;
  }

  function dueNode(task) {
    if (!task.due_date) {
      return el("span", { class: "task__due task__due--none", text: "—" });
    }
    const today = state.today;
    const isToday = Boolean(today) && task.due_date === today;
    const classes = ["task__due"];
    if (task.is_overdue) classes.push("is-overdue");
    else if (isToday && task.status !== "completed") classes.push("is-today");
    const label = isToday ? "Today" : formatDate(task.due_date);
    return el("span", { class: classes.join(" "), text: label, title: formatDate(task.due_date) });
  }

  function taskRow(task, index) {
    const completed = task.status === "completed";
    const row = el("article", {
      class: `task${completed ? " is-completed" : ""}`,
      dataset: { id: String(task.id), priority: task.priority },
      style: `--i:${Math.min(index, 12)}`,
    });

    const check = el("button", {
      class: "task__check",
      type: "button",
      "aria-label": completed ? "Mark as pending" : "Mark as completed",
      "aria-pressed": String(completed),
      title: completed ? "Mark as pending" : "Mark as completed",
      onclick: () => toggleComplete(task),
    });
    check.appendChild(svg(CHECK_ICON));

    const main = el("div", { class: "task__main" }, [
      el("h3", { class: "task__title", text: task.title, title: task.title }),
      task.description ? el("p", { class: "task__note", text: task.description, title: task.description }) : null,
    ]);

    const meta = el("div", { class: "task__meta" }, [
      el("span", { class: `tag tag--${task.priority}`, text: PRIORITY_LABEL[task.priority] }),
      el("span", {
        class: `pill pill--${task.status === "in_progress" ? "progress" : task.status}`,
        text: STATUS_LABEL[task.status],
      }),
      dueNode(task),
    ]);

    const editButton = el("button", {
      class: "icon-btn",
      type: "button",
      "aria-label": `Edit ${task.title}`,
      title: "Edit task",
      onclick: () => openTaskModal(task),
    });
    editButton.appendChild(svg(EDIT_ICON));

    const deleteButton = el("button", {
      class: "icon-btn icon-btn--danger",
      type: "button",
      "aria-label": `Delete ${task.title}`,
      title: "Delete task",
      onclick: () => askDelete(task),
    });
    deleteButton.appendChild(svg(TRASH_ICON));

    row.append(check, main, meta, el("div", { class: "task__actions" }, [editButton, deleteButton]));
    return row;
  }

  function renderTasks() {
    dom.list.replaceChildren();
    const tasks = state.tasks;

    if (!tasks.length) {
      dom.empty.hidden = false;
      const filtered = state.search || state.priority || state.view !== "all";
      dom.emptyText.textContent = filtered
        ? "No tasks match this view. Try clearing the search or filters."
        : "Add your first task to begin the ledger.";
      dom.emptyCta.textContent = filtered ? "Clear filters" : "Create a task";
      dom.emptyCta.onclick = filtered ? clearFilters : () => openTaskModal(null);
      dom.count.textContent = "0 tasks";
      return;
    }

    dom.empty.hidden = true;
    tasks.forEach((task, index) => dom.list.appendChild(taskRow(task, index)));

    const open = tasks.filter((task) => task.status !== "completed").length;
    dom.count.textContent = `${tasks.length} ${tasks.length === 1 ? "task" : "tasks"} · ${open} open · ${
      tasks.length - open
    } completed`;
  }

  function clearFilters() {
    state.search = "";
    state.priority = "";
    state.view = "all";
    dom.search.value = "";
    dom.priority.value = "";
    document.querySelectorAll(".nav__item").forEach((item) => {
      item.classList.toggle("is-active", item.dataset.view === "all");
    });
    refreshAll().catch(handleError);
  }

  /* ---------------- task form ---------------- */

  function openTaskModal(task) {
    state.editingId = task ? task.id : null;
    window.Ui.clearFormErrors(dom.form);
    dom.form.reset();
    dom.form.priority.value = "medium";
    dom.form.status.value = "pending";

    if (task) {
      dom.modalEyebrow.textContent = "Amend entry";
      dom.modalTitle.textContent = "Edit task";
      dom.submit.textContent = "Save changes";
      dom.form.title.value = task.title;
      dom.form.description.value = task.description || "";
      dom.form.priority.value = task.priority;
      dom.form.status.value = task.status;
      dom.form.due_date.value = task.due_date || "";
    } else {
      dom.modalEyebrow.textContent = "New entry";
      dom.modalTitle.textContent = "Add a task";
      dom.submit.textContent = "Save task";
    }

    dom.modal.hidden = false;
    document.body.style.overflow = "hidden";
    window.setTimeout(() => dom.form.title.focus({ preventScroll: true }), 40);
  }

  function closeTaskModal() {
    dom.modal.hidden = true;
    document.body.style.overflow = "";
    state.editingId = null;
  }

  function validateTask(payload) {
    let valid = true;
    if (payload.title.trim().replace(/\s+/g, " ").length < 3) {
      window.Ui.setFieldError(dom.form.title, "Give the task a title of at least 3 characters.");
      valid = false;
    }
    if (payload.description.length > 2000) {
      window.Ui.setFieldError(dom.form.description, "Notes are limited to 2000 characters.");
      valid = false;
    }
    if (payload.due_date && Number.isNaN(new Date(payload.due_date).getTime())) {
      window.Ui.setFieldError(dom.form.due_date, "Choose a valid date.");
      valid = false;
    }
    return valid;
  }

  async function submitTask(event) {
    event.preventDefault();
    window.Ui.clearFormErrors(dom.form);

    const payload = {
      title: dom.form.title.value.trim(),
      description: dom.form.description.value.trim(),
      priority: dom.form.priority.value,
      status: dom.form.status.value,
      due_date: dom.form.due_date.value || null,
    };
    if (!validateTask(payload)) return;

    const body = { ...payload };
    if (!body.due_date) {
      body.due_date = null;
      body.clear_due_date = true;
    }

    dom.submit.disabled = true;
    const original = dom.submit.textContent;
    dom.submit.textContent = "Saving…";

    try {
      if (state.editingId) {
        await window.Api.updateTask(state.editingId, body);
        toast("Task updated.");
      } else {
        await window.Api.createTask(body);
        toast("Task added to the ledger.");
      }
      closeTaskModal();
      await refreshAll();
    } catch (error) {
      const fieldMap = { title: "title", description: "description", due_date: "due_date" };
      Object.entries(error.fieldErrors || {}).forEach(([field, message]) => {
        const input = dom.form.querySelector(`[name="${fieldMap[field] || field}"]`);
        if (input) window.Ui.setFieldError(input, message);
      });
      window.Ui.showFormError(dom.form, error.message);
    } finally {
      dom.submit.disabled = false;
      dom.submit.textContent = original;
    }
  }

  /* ---------------- row actions ---------------- */

  async function toggleComplete(task) {
    const nextStatus = task.status === "completed" ? "pending" : "completed";
    try {
      await window.Api.updateTask(task.id, { status: nextStatus });
      await refreshAll();
      if (nextStatus === "completed") toast("Marked complete.");
    } catch (error) {
      handleError(error);
    }
  }

  function askDelete(task) {
    state.pendingDeleteId = task.id;
    dom.confirmText.textContent = `“${task.title}” will be removed from the ledger. This cannot be undone.`;
    dom.confirm.hidden = false;
    document.body.style.overflow = "hidden";
    dom.confirmDelete.focus({ preventScroll: true });
  }

  function closeConfirm() {
    dom.confirm.hidden = true;
    document.body.style.overflow = "";
    state.pendingDeleteId = null;
  }

  async function confirmDelete() {
    const id = state.pendingDeleteId;
    if (!id) return;
    dom.confirmDelete.disabled = true;
    try {
      await window.Api.deleteTask(id);
      closeConfirm();
      await refreshAll();
      toast("Task deleted.");
    } catch (error) {
      handleError(error);
    } finally {
      dom.confirmDelete.disabled = false;
    }
  }

  function handleError(error) {
    toast(error && error.message ? error.message : "Something went wrong.", "error");
  }

  /* ---------------- wiring ---------------- */

  document.getElementById("new-task-btn").addEventListener("click", () => openTaskModal(null));
  document.getElementById("modal-close").addEventListener("click", closeTaskModal);
  document.querySelectorAll("[data-close-modal]").forEach((node) => {
    node.addEventListener("click", closeTaskModal);
  });
  document.querySelectorAll("[data-close-confirm]").forEach((node) => {
    node.addEventListener("click", closeConfirm);
  });
  dom.confirmDelete.addEventListener("click", confirmDelete);
  dom.form.addEventListener("submit", submitTask);

  document.querySelectorAll(".nav__item").forEach((item) => {
    item.addEventListener("click", () => {
      document.querySelectorAll(".nav__item").forEach((node) => node.classList.remove("is-active"));
      item.classList.add("is-active");
      state.view = item.dataset.view;
      loadTasks().catch(handleError);
    });
  });

  dom.search.addEventListener(
    "input",
    window.Ui.debounce(() => {
      state.search = dom.search.value.trim();
      loadTasks().catch(handleError);
    }, 220)
  );

  dom.priority.addEventListener("change", () => {
    state.priority = dom.priority.value;
    loadTasks().catch(handleError);
  });

  dom.sort.addEventListener("change", () => {
    state.sort = dom.sort.value;
    loadTasks().catch(handleError);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!dom.confirm.hidden) closeConfirm();
      else if (!dom.modal.hidden) closeTaskModal();
    }
  });

  document.getElementById("logout-btn").addEventListener("click", async () => {
    try {
      await window.Api.logout();
    } catch (error) {
      /* signing out locally is enough even if the request fails */
    }
    window.Api.session.clear();
    window.location.replace("/");
  });

  /* ---------------- boot ---------------- */

  (async function init() {
    if (!window.Api.session.token) {
      window.location.replace("/");
      return;
    }

    const user = window.Api.session.user;
    if (user) {
      document.getElementById("user-name").textContent = user.name;
      document.getElementById("user-email").textContent = user.email;
      document.getElementById("user-avatar").textContent = window.Ui.initials(user.name);
    }
    document.getElementById("today-label").textContent = window.Ui.todayLabel();
    document.getElementById("sidebar-date").textContent = window.Ui.todayLabel().split(",")[0];

    dom.list.replaceChildren(
      el("div", { class: "skeleton" }),
      el("div", { class: "skeleton" }),
      el("div", { class: "skeleton" })
    );
    dom.count.textContent = "Loading the ledger…";

    try {
      const me = await window.Api.me();
      window.Api.session.save(window.Api.session.token, me);
      document.getElementById("user-name").textContent = me.name;
      document.getElementById("user-email").textContent = me.email;
      document.getElementById("user-avatar").textContent = window.Ui.initials(me.name);
      await refreshAll();
    } catch (error) {
      if (error.status === 401) {
        window.Api.session.clear();
        window.location.replace("/?expired=1");
        return;
      }
      handleError(error);
      dom.count.textContent = "Could not load tasks.";
    }
  })();
})();
