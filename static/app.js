// AI-assisted (OpenAI Codex), preserves the existing API and booking interactions.
(() => {
  const $ = (selector) => document.querySelector(selector);
  const state = { courtId: null, hour: null, user: null };

  function setMessage(message) {
    $("#message").textContent = message || "";
  }

  function setAuthMode(mode) {
    const registering = mode === "register";
    $("#login-form").hidden = registering;
    $("#register-form").hidden = !registering;
    $("#auth-login-tab").classList.toggle("active", !registering);
    $("#auth-register-tab").classList.toggle("active", registering);
    $("#auth-login-tab").setAttribute("aria-selected", String(!registering));
    $("#auth-register-tab").setAttribute("aria-selected", String(registering));
  }

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...(options.headers || {}),
      },
      credentials: "same-origin",
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const details = data.details ? ` (${Object.values(data.details).join("; ")})` : "";
      throw new Error(`${data.error || "Request failed"}${details}`);
    }
    return data;
  }

  function updateAccount(user) {
    state.user = user;
    $("#user-info").textContent = user ? `Hello, ${user.name}` : "Guest";
    $("#logout-btn").hidden = !user;
    $("#account-link").hidden = Boolean(user);
    $("#account-card").hidden = Boolean(user);
    $("#book-btn").disabled = !user || state.hour === null;
    if (user) loadBookings();
    else {
      $("#my-bookings").replaceChildren();
      $(".bookings-hint").textContent = "Sign in to see and manage your bookings.";
      $(".bookings-hint").hidden = false;
      setAuthMode("login");
    }
  }

  async function loadCourts() {
    const result = await api("/api/courts");
    const select = $("#court-select");
    select.replaceChildren();
    result.courts.forEach((court) => {
      const option = document.createElement("option");
      option.value = String(court.id);
      option.textContent = `${court.name} · ₹${court.price_per_hour}/hour`;
      select.append(option);
    });
    state.courtId = result.courts[0]?.id ?? null;
    if (state.courtId !== null) await loadSlots();
  }

  async function loadSlots() {
    const container = $("#slots");
    container.textContent = "Loading…";
    state.hour = null;
    $("#book-btn").disabled = true;
    $("#quote").textContent = "Select a time to see a quote.";
    try {
      const date = $("#date-input").value;
      const data = await api(`/api/courts/${state.courtId}/slots?date=${encodeURIComponent(date)}`);
      container.replaceChildren();
      data.slots.forEach((slot) => {
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.hour = String(slot.hour);
        button.textContent = slotLabel(slot.hour);
        button.className = slot.available ? "available" : "booked";
        button.disabled = !slot.available;
        if (slot.available) button.addEventListener("click", () => selectSlot(button, slot.hour));
        container.append(button);
      });
    } catch (error) {
      container.textContent = "Could not load slots.";
      setMessage(error.message || "Could not reach the server.");
    }
  }

  async function selectSlot(button, hour) {
    state.hour = hour;
    document.querySelectorAll("#slots button").forEach((slot) => slot.classList.remove("selected"));
    button.classList.add("selected");
    $("#book-btn").disabled = !state.user;
    await loadQuote();
  }

  async function loadQuote() {
    if (state.hour === null || state.courtId === null) return;
    $("#quote").textContent = "Loading quote…";
    try {
      const url = buildQuoteUrl(state.courtId, $("#date-input").value, state.hour, Number($("#hours-select").value));
      const quote = await api(url);
      $("#quote").textContent = quoteSummary(quote);
    } catch (error) {
      $("#quote").textContent = "";
      setMessage(error.message || "Could not reach the server.");
    }
  }

  async function loadBookings() {
    if (!state.user) return;
    const list = $("#my-bookings");
    try {
      const result = await api("/api/bookings/mine");
      list.replaceChildren();
      result.bookings.forEach((booking) => {
        const item = document.createElement("li");
        item.dataset.id = String(booking.id);
        item.append(document.createTextNode(
          `${booking.court_name} · ${booking.play_date} · ${slotLabel(booking.start_hour)} · ${booking.hours} hour(s) · ₹${booking.amount} · ${booking.status}`,
        ));
        if (booking.status === "booked") {
          const cancel = document.createElement("button");
          cancel.type = "button";
          cancel.className = "cancel-btn";
          cancel.textContent = "Cancel";
          cancel.addEventListener("click", () => cancelBooking(booking.id));
          item.append(cancel);
        }
        list.append(item);
      });
      const hint = $(".bookings-hint");
      hint.hidden = result.bookings.length > 0;
      hint.textContent = "No bookings yet. Choose a court to make your first reservation.";
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function cancelBooking(id) {
    try {
      await api(`/api/bookings/${id}/cancel`, { method: "POST" });
      setMessage("Booking cancelled.");
      await Promise.all([loadSlots(), loadBookings()]);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function handleAuth(event, endpoint) {
    event.preventDefault();
    setMessage("");
    const body = Object.fromEntries(new FormData(event.currentTarget).entries());
    try {
      const result = await api(endpoint, { method: "POST", body: JSON.stringify(body) });
      updateAccount(result.user);
      event.currentTarget.reset();
      setMessage(endpoint.endsWith("register") ? "Registered and logged in." : "Logged in.");
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function bookSelected() {
    if (!state.user || state.hour === null) return;
    $("#book-btn").disabled = true;
    try {
      const booking = await api("/api/bookings", {
        method: "POST",
        body: JSON.stringify({
          court_id: Number(state.courtId),
          date: $("#date-input").value,
          start_hour: state.hour,
          hours: Number($("#hours-select").value),
        }),
      });
      setMessage(`Booked! Booking #${booking.id} – ${formatRupees(booking.amount)}`);
      state.hour = null;
      await Promise.all([loadSlots(), loadBookings()]);
    } catch (error) {
      setMessage(error.message);
      $("#book-btn").disabled = false;
    }
  }

  async function initialize() {
    $("#date-input").value = todayISO();
    $("#date-input").min = todayISO();
    $("#year").textContent = String(new Date().getFullYear());
    $("#auth-login-tab").addEventListener("click", () => setAuthMode("login"));
    $("#auth-register-tab").addEventListener("click", () => setAuthMode("register"));
    $("#court-select").addEventListener("change", async (event) => {
      state.courtId = Number(event.target.value);
      await loadSlots();
    });
    $("#date-input").addEventListener("change", loadSlots);
    $("#hours-select").addEventListener("change", loadQuote);
    $("#book-btn").addEventListener("click", bookSelected);
    $("#login-form").addEventListener("submit", (event) => handleAuth(event, "/api/auth/login"));
    $("#register-form").addEventListener("submit", (event) => handleAuth(event, "/api/auth/register"));
    $("#logout-btn").addEventListener("click", async () => {
      try {
        await api("/api/auth/logout", { method: "POST", body: "{}" });
        updateAccount(null);
        setMessage("Logged out.");
      } catch (error) {
        setMessage(error.message);
      }
    });
    try {
      const me = await api("/api/auth/me");
      updateAccount(me.user);
    } catch (_error) {
      updateAccount(null);
    }
    try {
      await loadCourts();
    } catch (error) {
      setMessage(error.message || "Could not reach the server.");
      $("#slots").textContent = "The service is unavailable. Please retry shortly.";
    }
  }

  document.addEventListener("DOMContentLoaded", initialize);
})();
