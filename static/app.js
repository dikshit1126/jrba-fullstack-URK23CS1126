const state = {
  csrf: "", user: null, pendingSlot: null, toastTimer: null,
  availabilityRequest: 0, availabilityData: null,
};
const $ = (selector) => document.querySelector(selector);

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[character]);
}

function money(amount) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: "INR", maximumFractionDigits: 0,
  }).format(amount);
}

function readableDate(value) {
  return new Date(`${value}T12:00:00`).toLocaleDateString("en-IN", {
    weekday: "short", day: "numeric", month: "short", year: "numeric",
  });
}

async function api(path, options = {}) {
  const headers = { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) };
  if (["POST", "PUT", "PATCH", "DELETE"].includes((options.method || "GET").toUpperCase())) {
    headers["X-CSRF-Token"] = state.csrf;
  }
  const response = await fetch(path, { ...options, headers, credentials: "same-origin" });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error || "Something went wrong. Please try again.");
  return result;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => toast.classList.remove("show"), 3200);
}

function setUser(user) {
  state.user = user;
  const isStaff = user?.role === "staff";
  $("#account-label").textContent = user ? `Hi, ${user.name}` : "";
  $("#login-open").hidden = Boolean(user);
  $("#register-open").hidden = Boolean(user);
  $("#logout-button").hidden = !user;
  $("#my-bookings-link").hidden = !user || isStaff;
  $("#staff-link").hidden = !isStaff;
  $("#my-bookings").hidden = !user || isStaff;
  $("#staff-section").hidden = !isStaff;
  if (user) refreshBookings();
}

function setAuthMode(mode) {
  const registering = mode === "register";
  $("#auth-eyebrow").textContent = registering ? "LET’S GET YOU IN THE GAME" : "WELCOME BACK";
  $("#auth-title").innerHTML = registering ? "Join the <em>club.</em>" : "Good to see <em>you.</em>";
  $("#name-field").hidden = !registering;
  $("#name-field input").required = registering;
  $("#auth-form [name=password]").autocomplete = registering ? "new-password" : "current-password";
  $("#auth-submit").innerHTML = registering ? "Create account <span aria-hidden=\"true\">↗</span>" : "Log in <span aria-hidden=\"true\">↗</span>";
  $("#auth-switch").textContent = registering ? "Already have an account? Log in" : "New to Aadukalam? Create an account";
  $("#auth-form").dataset.mode = mode;
  $("#auth-error").textContent = "";
}

function openAuth(mode = "login") {
  setAuthMode(mode);
  $("#auth-dialog").showModal();
}

async function loadAvailability() {
  const target = $("#availability");
  const selectedDate = $("#booking-date").value;
  if (!selectedDate) {
    state.availabilityRequest += 1;
    state.availabilityData = null;
    $("#availability-summary").textContent = "";
    target.innerHTML = '<div class="empty-state">Choose a date to see courts and available times.</div>';
    return;
  }
  target.innerHTML = '<div class="empty-state">Finding your available courts…</div>';
  const requestNumber = ++state.availabilityRequest;
  const sport = $("#sport-filter").value;
  const duration = $("#duration-filter").value;
  const query = new URLSearchParams({ date: selectedDate, duration_hours: duration });
  if (sport) query.set("sport", sport);
  try {
    const data = await api(`/api/availability?${query}`);
    if (requestNumber !== state.availabilityRequest) return;
    state.availabilityData = data;
    renderAvailability(data);
  } catch (error) {
    if (requestNumber !== state.availabilityRequest) return;
    target.innerHTML = `<div class="empty-state">${escapeHTML(error.message)}</div>`;
  }
}

function renderAvailability(data) {
  const target = $("#availability");
  if (!data.courts.length) {
    $("#availability-summary").textContent = "";
    target.innerHTML = '<div class="empty-state">No courts are listed for this sport yet.</div>';
    return;
  }
  const search = $("#court-search").value.trim().toLocaleLowerCase();
  const courts = data.courts.filter((court) => court.name.toLocaleLowerCase().includes(search));
  const availableCount = courts.reduce((count, court) => count + court.slots.filter((slot) => slot.available).length, 0);
  $("#availability-summary").textContent = `${courts.length} ${courts.length === 1 ? "court" : "courts"} · ${availableCount} ${availableCount === 1 ? "session" : "sessions"} available · ${data.duration_hours} ${data.duration_hours === 1 ? "hour" : "hours"}`;
  if (!courts.length) {
    target.innerHTML = '<div class="empty-state">No courts match that search. Try another name or sport.</div>';
    return;
  }
  target.innerHTML = courts.map((court) => `
      <article class="court-row">
        <div class="court-info">
          <span class="court-sport">${escapeHTML(court.sport)}</span>
          <strong>${escapeHTML(court.name)}</strong>
          <span class="court-price"><strong>${money(court.price_per_hour * data.duration_hours)}</strong> / ${data.duration_hours} ${data.duration_hours === 1 ? "hour" : "hours"}</span>
        </div>
        <div class="slot-grid">
          ${court.slots.map((slot) => `
            <button class="slot-button" type="button" data-court="${court.id}" data-date="${escapeHTML(data.date)}" data-time="${escapeHTML(slot.start_time)}" data-duration="${data.duration_hours}" ${slot.available ? "" : "disabled"}>
              ${escapeHTML(slot.start_time)}<span>–${escapeHTML(slot.end_time)}</span>${slot.available ? "" : `<small>${escapeHTML(slot.reason || "Full")}</small>`}
            </button>`).join("")}
        </div>
      </article>`).join("");
  target.querySelectorAll(".slot-button:not(:disabled)").forEach((button) => {
    button.addEventListener("click", () => bookSlot({
      court_id: Number(button.dataset.court),
      date: button.dataset.date,
      start_time: button.dataset.time,
      duration_hours: Number(button.dataset.duration),
    }));
  });
}

async function bookSlot(slot) {
  if (!state.user) {
    state.pendingSlot = slot;
    openAuth("login");
    return;
  }
  try {
    await api("/api/bookings", { method: "POST", body: JSON.stringify(slot) });
    showToast("Court booked. See you on the court!");
    state.pendingSlot = null;
    await Promise.all([loadAvailability(), refreshBookings()]);
    const section = state.user.role === "staff" ? $("#staff-section") : $("#my-bookings");
    section.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showToast(error.message);
    loadAvailability();
  }
}

function historyMarkup(booking, staffView = false) {
  const statusClass = booking.status === "cancelled" ? "cancelled" : "";
  return `<article class="history-row">
    <strong>${escapeHTML(booking.court_name)}<span class="court-sport">${escapeHTML(booking.sport)}</span></strong>
    <span>${escapeHTML(readableDate(booking.booking_date))}<br>${escapeHTML(booking.start_time)} – ${escapeHTML(booking.end_time)}</span>
    ${staffView ? `<span>${escapeHTML(booking.customer_name)}<br>${escapeHTML(booking.customer_email)}</span>` : `<span>${money(booking.total_price)}</span>`}
    <span class="history-status ${statusClass}">${escapeHTML(booking.status)}${booking.status === "confirmed" ? `<br><strong>${money(booking.total_price)}</strong>` : ""}</span>
    ${booking.status === "confirmed" ? `<button class="cancel-button" type="button" data-booking="${booking.id}">Cancel</button>` : ""}
  </article>`;
}

function attachCancelHandlers(container) {
  container.querySelectorAll(".cancel-button").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm("Cancel this court booking?")) return;
      try {
        await api(`/api/bookings/${button.dataset.booking}`, { method: "DELETE" });
        showToast("Booking cancelled.");
        await Promise.all([loadAvailability(), refreshBookings()]);
      } catch (error) {
        showToast(error.message);
      }
    });
  });
}

async function refreshBookings() {
  if (!state.user) return;
  try {
    const bookings = await api("/api/bookings");
    const mine = $("#booking-history");
    if (state.user.role !== "staff") {
      mine.innerHTML = bookings.length
        ? bookings.map((booking) => historyMarkup(booking)).join("")
        : '<div class="empty-state">No bookings yet. Pick a court and make a game of it.</div>';
      attachCancelHandlers(mine);
    }
    if (state.user.role === "staff") {
      const staff = $("#staff-bookings");
      staff.innerHTML = bookings.length
        ? bookings.map((booking) => historyMarkup(booking, true)).join("")
        : '<div class="empty-state">There are no bookings yet.</div>';
      attachCancelHandlers(staff);
    }
  } catch (error) {
    showToast(error.message);
  }
}

async function initialize() {
  $("#year").textContent = new Date().getFullYear();
  const dateInput = $("#booking-date");
  const today = new Date();
  const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  dateInput.min = localToday;
  dateInput.value = localToday;
  dateInput.addEventListener("change", loadAvailability);
  $("#sport-filter").addEventListener("change", loadAvailability);
  $("#duration-filter").addEventListener("change", loadAvailability);
  $("#court-search").addEventListener("input", () => {
    if (state.availabilityData) renderAvailability(state.availabilityData);
  });
  document.querySelectorAll("[data-date-offset]").forEach((button) => {
    button.addEventListener("click", () => {
      const next = new Date();
      next.setDate(next.getDate() + Number(button.dataset.dateOffset));
      const localDate = new Date(next.getTime() - next.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
      dateInput.value = localDate;
      loadAvailability();
    });
  });
  document.querySelectorAll(".sport-card").forEach((card) => {
    card.addEventListener("click", () => {
      $("#sport-filter").value = card.dataset.sport;
      loadAvailability();
      $("#booking").scrollIntoView({ behavior: "smooth" });
    });
  });
  $("#login-open").addEventListener("click", () => openAuth("login"));
  $("#register-open").addEventListener("click", () => openAuth("register"));
  $("#mobile-menu").addEventListener("click", (event) => {
    const isOpen = event.currentTarget.getAttribute("aria-expanded") === "true";
    event.currentTarget.setAttribute("aria-expanded", String(!isOpen));
    event.currentTarget.setAttribute("aria-label", isOpen ? "Open navigation" : "Close navigation");
    $("#primary-nav").classList.toggle("is-open", !isOpen);
  });
  document.querySelectorAll("#primary-nav a").forEach((link) => {
    link.addEventListener("click", () => {
      $("#primary-nav").classList.remove("is-open");
      $("#mobile-menu").setAttribute("aria-expanded", "false");
      $("#mobile-menu").setAttribute("aria-label", "Open navigation");
    });
  });
  $("#dialog-close").addEventListener("click", () => $("#auth-dialog").close());
  $("#auth-switch").addEventListener("click", () => setAuthMode($("#auth-form").dataset.mode === "login" ? "register" : "login"));
  $("#auth-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const mode = formElement.dataset.mode;
    const body = Object.fromEntries(form.entries());
    $("#auth-submit").disabled = true;
    $("#auth-error").textContent = "";
    try {
      const result = await api(mode === "register" ? "/api/auth/register" : "/api/auth/login", {
        method: "POST", body: JSON.stringify(body),
      });
      state.csrf = result.csrf_token;
      setUser(result.user);
      formElement.reset();
      $("#auth-dialog").close();
      showToast(mode === "register" ? "Welcome to Aadukalam!" : `Welcome back, ${result.user.name}.`);
      if (state.pendingSlot) bookSlot(state.pendingSlot);
    } catch (error) {
      $("#auth-error").textContent = error.message;
    } finally {
      $("#auth-submit").disabled = false;
    }
  });
  $("#logout-button").addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST", body: "{}" });
      state.user = null;
      state.csrf = "";
      setUser(null);
      const fresh = await api("/api/session");
      state.csrf = fresh.csrf_token;
      $("#booking-history").innerHTML = "";
      $("#staff-bookings").innerHTML = "";
      showToast("You have been logged out.");
    } catch (error) {
      showToast(error.message);
    }
  });

  try {
    const current = await api("/api/session");
    state.csrf = current.csrf_token;
    setUser(current.user);
    await loadAvailability();
  } catch (error) {
    showToast(error.message);
  }
}

document.addEventListener("DOMContentLoaded", initialize);
