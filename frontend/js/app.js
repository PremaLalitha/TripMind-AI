/**
 * Client-side router, authentication flow (Login & Registration),
 * and profile form wiring for AI Travel Sidekick.
 */

import { apiRequest, clearToken, getToken, setToken } from "/static/js/api.js";
import { PAGE_DEFINITIONS } from "/static/js/views.js";

const appState = {
  user: null,
  profile: null,
  health: null,
  conversations: [],
  activeConversation: null,
  destinations: [],
  trips: [],
  activeTrip: null,
  itineraryVersions: [],
  feedbackEntries: [],
  historyInspectTripId: null,
  memoryDashboard: null,
  activeMemories: [],
};

const homeScreen = document.getElementById("home-screen");
const authScreen = document.getElementById("auth-screen");
const appShell = document.getElementById("app-shell");
const pageTitleEl = document.getElementById("page-title");
const pageContentEl = document.getElementById("page-content");
const authAlertEl = document.getElementById("auth-alert");
const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const sidebarEl = document.getElementById("sidebar");
const sidebarBackdropEl = document.getElementById("sidebar-backdrop");
const menuToggleBtn = document.getElementById("menu-toggle");
const logoutBtn = document.getElementById("logout-btn");
const navUsernameEl = document.getElementById("nav-username");
const navEmailEl = document.getElementById("nav-email");
const travellerContextPillEl = document.getElementById("traveller-context-pill");

function showAuthAlert(message, type = "error") {
  authAlertEl.className = `alert alert-${type}`;
  authAlertEl.textContent = message;
  authAlertEl.classList.remove("hidden");
}

function clearAuthAlert() {
  authAlertEl.classList.add("hidden");
  authAlertEl.textContent = "";
}

function setAuthTab(mode) {
  clearAuthAlert();
  if (mode === "register") {
    tabRegister.classList.add("active");
    tabLogin.classList.remove("active");
    registerForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
  } else {
    tabLogin.classList.add("active");
    tabRegister.classList.remove("active");
    loginForm.classList.remove("hidden");
    registerForm.classList.add("hidden");
  }
}

function closeMobileSidebar() {
  sidebarEl.classList.remove("open");
  sidebarBackdropEl.classList.remove("open");
}

function updateActiveNav(route) {
  document.querySelectorAll(".nav-link").forEach((link) => {
    const target = link.getAttribute("href").replace("#", "");
    link.classList.toggle("active", target === route);
  });
}

function updateTravellerPill() {
  if (!travellerContextPillEl) return;
  const loc = appState.profile && appState.profile.starting_location;
  if (loc) {
    travellerContextPillEl.textContent = `From ${loc}`;
    travellerContextPillEl.classList.remove("hidden");
  } else {
    travellerContextPillEl.classList.add("hidden");
  }
}

async function loadSessionData() {
  const [user, profile] = await Promise.all([
    apiRequest("/api/auth/me"),
    apiRequest("/api/profile"),
  ]);
  appState.user = user;
  appState.profile = profile;

  navUsernameEl.textContent = profile.full_name || user.username;
  navEmailEl.textContent = user.email;
  updateTravellerPill();
}

function showHomeScreen() {
  appShell.classList.add("hidden");
  authScreen.classList.add("hidden");
  homeScreen.classList.remove("hidden");
}

function showAuthScreen(mode = "login") {
  homeScreen.classList.add("hidden");
  appShell.classList.add("hidden");
  authScreen.classList.remove("hidden");
  setAuthTab(mode);
}

function showAppShell() {
  homeScreen.classList.add("hidden");
  authScreen.classList.add("hidden");
  appShell.classList.remove("hidden");
}

function bindProfileForm() {
  const form = document.getElementById("profile-form");
  if (!form) return;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const feedbackEl = document.getElementById("profile-feedback");
    const rawInterests = form.preferred_interests.value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    const payload = {
      full_name: form.full_name.value.trim() || null,
      starting_location: form.starting_location.value.trim() || null,
      preferred_interests: rawInterests,
      preferred_pace: form.preferred_pace.value || null,
      budget_preference: form.budget_preference.value || null,
      accommodation_preference: form.accommodation_preference.value.trim() || null,
      transport_preference: form.transport_preference.value.trim() || null,
    };

    try {
      const updated = await apiRequest("/api/profile", {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      appState.profile = updated;
      navUsernameEl.textContent = updated.full_name || appState.user.username;
      updateTravellerPill();
      renderCurrentRoute();
      const refreshedFeedback = document.getElementById("profile-feedback");
      if (refreshedFeedback) {
        refreshedFeedback.innerHTML =
          '<div class="alert alert-success">Profile saved to SQLite successfully.</div>';
      }
    } catch (err) {
      feedbackEl.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
    }
  });
}

async function ensureConversationsLoaded() {
  const list = await apiRequest("/api/chat/conversations");
  appState.conversations = list;
  if (!appState.activeConversation && list.length > 0) {
    appState.activeConversation = await apiRequest(`/api/chat/conversations/${list[0].id}`);
  } else if (appState.activeConversation) {
    const stillExists = list.some((c) => c.id === appState.activeConversation.id);
    if (!stillExists) {
      appState.activeConversation = list.length
        ? await apiRequest(`/api/chat/conversations/${list[0].id}`)
        : null;
    }
  }
}

function bindAssistantHandlers() {
  const newChatBtn = document.getElementById("new-chat-btn");
  const chatForm = document.getElementById("chat-form");
  const chatMessagesEl = document.getElementById("chat-messages");
  if (chatMessagesEl) {
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
  }

  if (newChatBtn) {
    newChatBtn.addEventListener("click", async () => {
      const created = await apiRequest("/api/chat/conversations", {
        method: "POST",
        body: JSON.stringify({ title: "New Travel Chat" }),
      });
      appState.activeConversation = await apiRequest(`/api/chat/conversations/${created.id}`);
      await ensureConversationsLoaded();
      renderCurrentRoute();
    });
  }

  document.querySelectorAll(".chat-conv-item[data-conv-id]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = btn.getAttribute("data-conv-id");
      appState.activeConversation = await apiRequest(`/api/chat/conversations/${id}`);
      renderCurrentRoute();
    });
  });

  const handleDeleteConv = async (id) => {
    if (!window.confirm("Delete this travel chat?")) return;
    await apiRequest(`/api/chat/conversations/${id}`, { method: "DELETE" });
    if (appState.activeConversation && appState.activeConversation.id === Number(id)) {
      appState.activeConversation = null;
    }
    await ensureConversationsLoaded();
    renderCurrentRoute();
  };

  const delActiveChatBtn = document.getElementById("delete-active-chat-btn");
  if (delActiveChatBtn) {
    delActiveChatBtn.addEventListener("click", () =>
      handleDeleteConv(delActiveChatBtn.getAttribute("data-conv-id"))
    );
  }

  document.querySelectorAll(".delete-conv-btn").forEach((btn) => {
    btn.addEventListener("click", () =>
      handleDeleteConv(btn.getAttribute("data-conv-id"))
    );
  });

  if (chatForm) {
    chatForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const inputEl = document.getElementById("chat-input");
      const sendBtn = document.getElementById("chat-send-btn");
      const errEl = document.getElementById("chat-error");
      const text = inputEl.value.trim();
      if (!text) return;

      errEl.innerHTML = "";
      sendBtn.disabled = true;
      sendBtn.textContent = "Thinking...";

      try {
        if (!appState.activeConversation) {
          const created = await apiRequest("/api/chat/conversations", {
            method: "POST",
            body: JSON.stringify({ title: "New Travel Chat" }),
          });
          appState.activeConversation = await apiRequest(`/api/chat/conversations/${created.id}`);
        }

        await apiRequest(`/api/chat/conversations/${appState.activeConversation.id}/messages`, {
          method: "POST",
          body: JSON.stringify({ message: text }),
        });
        appState.activeConversation = await apiRequest(
          `/api/chat/conversations/${appState.activeConversation.id}`
        );
        await ensureConversationsLoaded();
        renderCurrentRoute();
      } catch (err) {
        errEl.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
        sendBtn.disabled = false;
        sendBtn.textContent = "Send";
      }
    });
  }

  const convertBtn = document.getElementById("convert-chat-trip-btn");
  if (convertBtn && appState.activeConversation) {
    convertBtn.addEventListener("click", async () => {
      convertBtn.disabled = true;
      convertBtn.textContent = "Creating Trip...";
      try {
        const trip = await apiRequest(
          `/api/trips/from-conversation/${appState.activeConversation.id}`,
          { method: "POST" }
        );
        appState.activeTrip = trip;
        await ensureTripsLoaded();
        window.location.hash = "#planner";
      } catch (err) {
        const errEl = document.getElementById("chat-error");
        if (errEl) errEl.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
        convertBtn.disabled = false;
        convertBtn.textContent = "Create Trip from This Chat";
      }
    });
  }
}

async function ensureTripsLoaded(route = "") {
  const list = await apiRequest("/api/trips");
  appState.trips = list;

  if (route === "itinerary" && appState.historyInspectTripId) {
    const inspected = list.find((t) => t.id === appState.historyInspectTripId);
    appState.activeTrip = inspected || null;
  } else if (["planner", "itinerary", "budget"].includes(route)) {
    const planningOnly = list.filter((t) => t.status === "planning");
    if (appState.activeTrip && appState.activeTrip.status === "planning") {
      const matched = planningOnly.find((t) => t.id === appState.activeTrip.id);
      appState.activeTrip = matched || (planningOnly.length ? planningOnly[0] : null);
    } else {
      appState.activeTrip = planningOnly.length ? planningOnly[0] : null;
    }
  } else {
    if (!appState.activeTrip && list.length > 0) {
      appState.activeTrip = list[0];
    } else if (appState.activeTrip) {
      const matched = list.find((t) => t.id === appState.activeTrip.id);
      appState.activeTrip = matched || (list.length ? list[0] : null);
    }
  }

  if (appState.activeTrip) {
    appState.itineraryVersions = await apiRequest(
      `/api/trips/${appState.activeTrip.id}/itineraries`
    );
  } else {
    appState.itineraryVersions = [];
  }
}

function bindTripSelectorHandler() {
  const sel = document.getElementById("active-trip-select");
  if (!sel) return;
  sel.addEventListener("change", async () => {
    const id = Number(sel.value);
    appState.activeTrip = await apiRequest(`/api/trips/${id}`);
    appState.itineraryVersions = await apiRequest(`/api/trips/${id}/itineraries`);
    renderCurrentRoute();
  });
}

function renderLeafletMap(containerId, markers) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (typeof window.L === "undefined") {
    el.innerHTML = `<div style="padding:1rem;" class="card-muted">Map coordinates available (${markers
      .map((m) => `${m.name}: ${m.lat.toFixed(2)}, ${m.lng.toFixed(2)}`)
      .join(" | ")}). Load online to view OpenStreetMap tiles.</div>`;
    return;
  }
  const first = markers[0] || { lat: 11.41, lng: 76.69, name: "South India" };
  const map = window.L.map(el).setView([first.lat, first.lng], markers.length > 1 ? 5 : 9);
  window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);
  markers.forEach((m) => {
    window.L.marker([m.lat, m.lng]).addTo(map).bindPopup(`<strong>${m.name}</strong>`);
  });
}

function bindDiscoverHandlers() {
  renderLeafletMap("discover-map", appState.destinations || []);
  document.querySelectorAll(".quick-plan-dest-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dest = btn.getAttribute("data-dest");
      window.location.hash = "#planner";
      setTimeout(() => {
        const input = document.getElementById("tp-destination");
        if (input && dest) input.value = dest;
      }, 50);
    });
  });
}

function bindPlannerHandlers() {
  bindTripSelectorHandler();
  const form = document.getElementById("create-trip-form");
  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const fb = document.getElementById("planner-feedback");
      const interests = form.interests.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const payload = {
        destination: form.destination.value.trim(),
        origin: form.origin.value.trim() || null,
        duration_days: Number(form.duration_days.value),
        travellers_count: Number(form.travellers_count.value),
        budget_amount: form.budget_amount.value ? Number(form.budget_amount.value) : null,
        interests,
        transport_preference: form.transport_preference.value.trim() || null,
      };
      try {
        const created = await apiRequest("/api/trips", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        appState.activeTrip = created;
        await ensureTripsLoaded();
        renderCurrentRoute();
      } catch (err) {
        if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
      }
    });
  }

  const genBtn = document.getElementById("generate-itinerary-btn");
  if (genBtn && appState.activeTrip) {
    genBtn.addEventListener("click", async () => {
      const fb = document.getElementById("planner-feedback");
      const noteEl = document.getElementById("generate-note-input");
      const overrideEl = document.getElementById("override-memories-checkbox");
      genBtn.disabled = true;
      genBtn.textContent = "Generating with Llama...";
      try {
        const updated = await apiRequest(
          `/api/trips/${appState.activeTrip.id}/generate-itinerary`,
          {
            method: "POST",
            body: JSON.stringify({
              feedback_note: noteEl ? noteEl.value.trim() || null : null,
              override_memories: overrideEl ? Boolean(overrideEl.checked) : false,
            }),
          }
        );
        appState.activeTrip = updated;
        await ensureTripsLoaded("itinerary");
        window.location.hash = "#itinerary";
      } catch (err) {
        if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
        genBtn.disabled = false;
        genBtn.textContent = "Generate AI Itinerary (Llama)";
      }
    });
  }

  const advBtn = document.getElementById("advance-stage-btn");
  if (advBtn && appState.activeTrip) {
    advBtn.addEventListener("click", async () => {
      appState.activeTrip = await apiRequest(`/api/trips/${appState.activeTrip.id}/stage`, {
        method: "POST",
        body: JSON.stringify({ action: "advance" }),
      });
      await ensureTripsLoaded();
      renderCurrentRoute();
    });
  }

  const rejBtn = document.getElementById("reject-stage-btn");
  if (rejBtn && appState.activeTrip) {
    rejBtn.addEventListener("click", async () => {
      appState.activeTrip = await apiRequest(`/api/trips/${appState.activeTrip.id}/stage`, {
        method: "POST",
        body: JSON.stringify({ action: "request_alternatives" }),
      });
      await ensureTripsLoaded();
      renderCurrentRoute();
    });
  }

  const delBtn = document.getElementById("delete-selected-trip-btn");
  if (delBtn && appState.activeTrip) {
    delBtn.addEventListener("click", async () => {
      if (!window.confirm(`Delete "${appState.activeTrip.title}"?`)) return;
      await apiRequest(`/api/trips/${appState.activeTrip.id}`, { method: "DELETE" });
      appState.activeTrip = null;
      await ensureTripsLoaded();
      renderCurrentRoute();
    });
  }
}

function readEditedDayPlansFromDom(existingDays) {
  const cards = Array.from(document.querySelectorAll(".day-card"));
  return cards.map((card, idx) => {
    const base = existingDays[idx] || {
      approx_travel_time: "Approx. 1-2 hours",
      rest_periods: "Evening rest",
    };
    const dest = card.querySelector(".day-dest-input").value.trim() || base.destination;
    const cost = Number(card.querySelector(".day-cost-input").value || 0);
    const places = card.querySelector(".day-places-input").value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const activities = card.querySelector(".day-activities-input").value
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    return {
      day_number: idx + 1,
      destination: dest,
      places_to_visit: places,
      activities,
      approx_travel_time: base.approx_travel_time || "Approx. 1-2 hours",
      estimated_expenses: cost,
      rest_periods: base.rest_periods || "Afternoon/evening rest",
    };
  });
}

function bindItineraryHandlers() {
  bindTripSelectorHandler();
  const exitInspectBtn = document.getElementById("exit-history-inspect-btn");
  if (exitInspectBtn) {
    exitInspectBtn.addEventListener("click", async () => {
      appState.historyInspectTripId = null;
      await ensureTripsLoaded("itinerary");
      renderCurrentRoute();
    });
  }
  const trip = appState.activeTrip;
  if (trip && trip.coordinates) {
    renderLeafletMap("itinerary-map", [trip.coordinates]);
  }
  if (!trip || !trip.active_itinerary) return;

  const fb = document.getElementById("itinerary-feedback");
  const currentDays = trip.active_itinerary.day_plans || [];

  const saveDayList = async (dayList, successMsg) => {
    try {
      appState.activeTrip = await apiRequest(`/api/trips/${trip.id}/itineraries/active`, {
        method: "PUT",
        body: JSON.stringify({ day_plans: dayList }),
      });
      await ensureTripsLoaded();
      renderCurrentRoute();
      const el = document.getElementById("itinerary-feedback");
      if (el) el.innerHTML = `<div class="alert alert-success">${successMsg}</div>`;
    } catch (err) {
      if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
    }
  };

  document.querySelectorAll(".move-day-up-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.getAttribute("data-idx"));
      const edited = readEditedDayPlansFromDom(currentDays);
      if (idx > 0) {
        [edited[idx - 1], edited[idx]] = [edited[idx], edited[idx - 1]];
        await saveDayList(edited, "Reordered days and saved new itinerary version.");
      }
    });
  });

  document.querySelectorAll(".move-day-down-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.getAttribute("data-idx"));
      const edited = readEditedDayPlansFromDom(currentDays);
      if (idx < edited.length - 1) {
        [edited[idx], edited[idx + 1]] = [edited[idx + 1], edited[idx]];
        await saveDayList(edited, "Reordered days and saved new itinerary version.");
      }
    });
  });

  document.querySelectorAll(".remove-day-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const idx = Number(btn.getAttribute("data-idx"));
      const edited = readEditedDayPlansFromDom(currentDays);
      if (edited.length > 1) {
        edited.splice(idx, 1);
        await saveDayList(edited, "Removed day and saved new itinerary version.");
      } else if (fb) {
        fb.innerHTML = `<div class="alert alert-error">An itinerary must keep at least 1 day.</div>`;
      }
    });
  });

  document.querySelectorAll(".regen-day-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const dayNum = Number(btn.getAttribute("data-day"));
      const instruction = window.prompt(
        `How should Llama adjust Day ${dayNum}?`,
        "Suggest relaxed alternatives with shorter travel"
      );
      if (!instruction) return;
      btn.disabled = true;
      btn.textContent = "Regenerating...";
      try {
        appState.activeTrip = await apiRequest(
          `/api/trips/${trip.id}/itineraries/regenerate-day`,
          {
            method: "POST",
            body: JSON.stringify({ day_number: dayNum, instruction }),
          }
        );
        await ensureTripsLoaded();
        renderCurrentRoute();
      } catch (err) {
        if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
        btn.disabled = false;
        btn.textContent = `Regenerate Day ${dayNum} (Llama)`;
      }
    });
  });

  const addBtn = document.getElementById("add-day-btn");
  if (addBtn) {
    addBtn.addEventListener("click", async () => {
      const edited = readEditedDayPlansFromDom(currentDays);
      edited.push({
        day_number: edited.length + 1,
        destination: trip.destination,
        places_to_visit: ["Local viewpoint"],
        activities: ["Relaxed exploration"],
        approx_travel_time: "Approx. 1 hour",
        estimated_expenses: 2500,
        rest_periods: "Evening rest",
      });
      await saveDayList(edited, "Added a new destination day and saved new version.");
    });
  }

  const saveBtn = document.getElementById("save-itinerary-btn");
  if (saveBtn) {
    saveBtn.addEventListener("click", async () => {
      const edited = readEditedDayPlansFromDom(currentDays);
      await saveDayList(edited, "Saved manual edits as a new itinerary version.");
    });
  }

  const approveBtn = document.getElementById("approve-itinerary-btn");
  if (approveBtn) {
    approveBtn.addEventListener("click", async () => {
      await apiRequest(`/api/trips/${trip.id}/itineraries/approve`, {
        method: "POST",
      });
      appState.historyInspectTripId = null;
      await ensureTripsLoaded("itinerary");
      renderCurrentRoute();
    });
  }

  const deleteActiveBtn = document.getElementById("delete-active-itinerary-btn");
  if (deleteActiveBtn) {
    deleteActiveBtn.addEventListener("click", async () => {
      const itId = Number(deleteActiveBtn.getAttribute("data-itinerary-id"));
      if (!window.confirm("Delete this itinerary version?")) return;
      appState.activeTrip = await apiRequest(`/api/trips/${trip.id}/itineraries/${itId}`, {
        method: "DELETE",
      });
      await ensureTripsLoaded("itinerary");
      renderCurrentRoute();
    });
  }

  document.querySelectorAll(".delete-itinerary-version-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const itId = Number(btn.getAttribute("data-itinerary-id"));
      if (!window.confirm("Delete this itinerary version?")) return;
      appState.activeTrip = await apiRequest(`/api/trips/${trip.id}/itineraries/${itId}`, {
        method: "DELETE",
      });
      await ensureTripsLoaded("itinerary");
      renderCurrentRoute();
    });
  });
}

function bindBudgetHandlers() {
  bindTripSelectorHandler();
  const form = document.getElementById("budget-update-form");
  if (form && appState.activeTrip) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const val = Number(document.getElementById("new-budget-input").value);
      appState.activeTrip = await apiRequest(`/api/trips/${appState.activeTrip.id}`, {
        method: "PATCH",
        body: JSON.stringify({ budget_amount: val }),
      });
      await ensureTripsLoaded();
      renderCurrentRoute();
      const fb = document.getElementById("budget-feedback");
      if (fb) fb.innerHTML = `<div class="alert alert-success">Trip budget updated.</div>`;
    });
  }
}

function bindHistoryHandlers() {
  document.querySelectorAll(".open-trip-itinerary-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-trip-id"));
      appState.historyInspectTripId = id;
      appState.activeTrip = await apiRequest(`/api/trips/${id}`);
      appState.itineraryVersions = await apiRequest(`/api/trips/${id}/itineraries`);
      window.location.hash = "#itinerary";
    });
  });

  document.querySelectorAll(".mark-trip-completed-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-trip-id"));
      await apiRequest(`/api/trips/${id}/complete`, { method: "POST" });
      await ensureTripsLoaded();
      renderCurrentRoute();
    });
  });

  document.querySelectorAll(".delete-trip-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-trip-id"));
      if (!window.confirm("Delete this trip and its saved itineraries?")) return;
      await apiRequest(`/api/trips/${id}`, { method: "DELETE" });
      if (appState.activeTrip && appState.activeTrip.id === id) {
        appState.activeTrip = null;
      }
      await ensureTripsLoaded();
      renderCurrentRoute();
    });
  });
}

function parseNullableBool(val) {
  if (val === "true") return true;
  if (val === "false") return false;
  return null;
}

function bindFeedbackHandlers() {
  const form = document.getElementById("feedback-form");
  const alertEl = document.getElementById("feedback-form-alert");

  if (form) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (alertEl) alertEl.innerHTML = "";
      const enjoyed = form.enjoyed_places.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      const disliked = form.disliked_activities.value
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);

      const payload = {
        trip_id: Number(form.trip_id.value),
        overall_rating: Number(form.overall_rating.value),
        enjoyed_places: enjoyed,
        disliked_activities: disliked,
        journey_tiring: parseNullableBool(form.journey_tiring.value),
        itinerary_too_busy: parseNullableBool(form.itinerary_too_busy.value),
        budget_realistic: parseNullableBool(form.budget_realistic.value),
        accommodation_satisfactory: parseNullableBool(form.accommodation_satisfactory.value),
        preferred_changes: form.preferred_changes.value.trim() || null,
        free_text_notes: form.free_text_notes.value.trim() || null,
      };

      try {
        await apiRequest("/api/feedback", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        appState.feedbackEntries = await apiRequest("/api/feedback");
        renderCurrentRoute();
        const refreshedAlert = document.getElementById("feedback-form-alert");
        if (refreshedAlert) {
          refreshedAlert.innerHTML =
            '<div class="alert alert-success">Post-trip feedback saved!</div>';
        }
      } catch (err) {
        if (alertEl) alertEl.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
      }
    });
  }

  document.querySelectorAll(".delete-feedback-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-fb-id"));
      await apiRequest(`/api/feedback/${id}`, { method: "DELETE" });
      appState.feedbackEntries = await apiRequest("/api/feedback");
      renderCurrentRoute();
    });
  });
}

function bindMemoryHandlers() {
  const fb = document.getElementById("memory-feedback");
  const syncBtn = document.getElementById("sync-memories-btn");
  if (syncBtn) {
    syncBtn.addEventListener("click", async () => {
      await apiRequest("/api/memories/sync-from-feedback", { method: "POST" });
      appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
      renderCurrentRoute();
    });
  }

  const addForm = document.getElementById("add-memory-form");
  if (addForm) {
    addForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (fb) fb.innerHTML = "";
      try {
        await apiRequest("/api/memories", {
          method: "POST",
          body: JSON.stringify({
            preference_category: addForm.preference_category.value.trim(),
            preference_value: addForm.preference_value.value.trim(),
            polarity: addForm.polarity.value,
          }),
        });
        appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
        renderCurrentRoute();
      } catch (err) {
        if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
      }
    });
  }

  document.querySelectorAll(".toggle-memory-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-mem-id"));
      const nextActive = btn.getAttribute("data-next-active") === "true";
      await apiRequest(`/api/memories/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: nextActive }),
      });
      appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
      renderCurrentRoute();
    });
  });

  document.querySelectorAll(".edit-memory-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-mem-id"));
      const currentVal = btn.getAttribute("data-current-val") || "";
      const updated = window.prompt("Edit learned preference:", currentVal);
      if (!updated || updated.trim() === currentVal) return;
      try {
        await apiRequest(`/api/memories/${id}`, {
          method: "PATCH",
          body: JSON.stringify({ preference_value: updated.trim() }),
        });
        appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
        renderCurrentRoute();
      } catch (err) {
        if (fb) fb.innerHTML = `<div class="alert alert-error">${err.message}</div>`;
      }
    });
  });

  document.querySelectorAll(".delete-memory-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.getAttribute("data-mem-id"));
      await apiRequest(`/api/memories/${id}`, { method: "DELETE" });
      appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
      renderCurrentRoute();
    });
  });
}

async function renderCurrentRoute() {
  const rawHash = window.location.hash.replace("#", "") || "";

  if (!getToken() || !appState.user) {
    if (rawHash === "login") {
      showAuthScreen("login");
    } else if (rawHash === "register") {
      showAuthScreen("register");
    } else {
      showHomeScreen();
      if (rawHash === "features" || rawHash === "how-it-works") {
        const target = document.getElementById(rawHash);
        if (target) target.scrollIntoView({ behavior: "smooth" });
      }
    }
    return;
  }

  const route = PAGE_DEFINITIONS[rawHash] ? rawHash : "dashboard";
  const page = PAGE_DEFINITIONS[route];

  if (route !== "itinerary") {
    appState.historyInspectTripId = null;
  }

  if (route === "assistant") {
    const [memories] = await Promise.all([
      apiRequest("/api/memories"),
      ensureConversationsLoaded(),
    ]);
    appState.activeMemories = memories.filter((m) => m.is_active);
  } else if (route === "discover") {
    appState.destinations = await apiRequest("/api/trips/discover/destinations");
  } else if (route === "memory") {
    appState.memoryDashboard = await apiRequest("/api/memories/dashboard");
  } else if (["dashboard", "planner", "itinerary", "budget", "history", "feedback"].includes(route)) {
    await ensureTripsLoaded(route);
    if (route === "planner") {
      const memories = await apiRequest("/api/memories");
      appState.activeMemories = memories.filter((m) => m.is_active);
    }
    if (route === "history" || route === "feedback") {
      appState.feedbackEntries = await apiRequest("/api/feedback");
    }
  }

  showAppShell();
  updateActiveNav(route);
  pageTitleEl.textContent = page.title;
  pageContentEl.innerHTML = page.render(appState);

  if (route === "profile") {
    bindProfileForm();
  } else if (route === "assistant") {
    bindAssistantHandlers();
  } else if (route === "discover") {
    bindDiscoverHandlers();
  } else if (route === "planner") {
    bindPlannerHandlers();
  } else if (route === "itinerary") {
    bindItineraryHandlers();
  } else if (route === "budget") {
    bindBudgetHandlers();
  } else if (route === "feedback") {
    bindFeedbackHandlers();
  } else if (route === "memory") {
    bindMemoryHandlers();
  } else if (route === "history") {
    bindHistoryHandlers();
  }
  closeMobileSidebar();
}

tabLogin.addEventListener("click", () => {
  window.location.hash = "#login";
  setAuthTab("login");
});

tabRegister.addEventListener("click", () => {
  window.location.hash = "#register";
  setAuthTab("register");
});

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAuthAlert();

  try {
    const res = await apiRequest("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        identifier: loginForm.identifier.value.trim(),
        password: loginForm.password.value,
      }),
    });
    setToken(res.access_token);
    await loadSessionData();
    window.location.hash = "#dashboard";
    renderCurrentRoute();
  } catch (err) {
    showAuthAlert(err.message);
  }
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearAuthAlert();

  try {
    const res = await apiRequest("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: registerForm.full_name.value.trim() || null,
        username: registerForm.username.value.trim(),
        email: registerForm.email.value.trim(),
        password: registerForm.password.value,
      }),
    });
    setToken(res.access_token);
    await loadSessionData();
    window.location.hash = "#profile";
    renderCurrentRoute();
  } catch (err) {
    showAuthAlert(err.message);
  }
});

logoutBtn.addEventListener("click", async () => {
  try {
    await apiRequest("/api/auth/logout", { method: "POST" });
  } catch (_ignored) {
    // Clear local session even if token already expired
  }
  clearToken();
  appState.user = null;
  appState.profile = null;
  appState.conversations = [];
  appState.activeConversation = null;
  appState.trips = [];
  appState.activeTrip = null;
  appState.itineraryVersions = [];
  appState.feedbackEntries = [];
  window.location.hash = "#home";
  showHomeScreen();
});

menuToggleBtn.addEventListener("click", () => {
  sidebarEl.classList.toggle("open");
  sidebarBackdropEl.classList.toggle("open");
});

sidebarBackdropEl.addEventListener("click", closeMobileSidebar);
document.querySelectorAll('.nav-link[href="#itinerary"]').forEach((el) => {
  el.addEventListener("click", () => {
    appState.historyInspectTripId = null;
  });
});
window.addEventListener("hashchange", renderCurrentRoute);

async function bootstrap() {
  if (getToken()) {
    try {
      await loadSessionData();
      renderCurrentRoute();
      return;
    } catch (_err) {
      clearToken();
    }
  }
  renderCurrentRoute();
}

bootstrap();
