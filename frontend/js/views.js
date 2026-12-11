/**
 * View renderers for all 12 UI pages specified in Section 9.
 * Pages connected in Phase 4/5 use live backend data; upcoming modules
 * display structured workspaces without fabricated AI or itinerary data.
 */

function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderUpcomingModule(title, phaseLabel, summary, capabilities) {
  const items = capabilities.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  return `
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">${escapeHtml(title)}</h2>
        <span class="badge badge-amber">${escapeHtml(phaseLabel)}</span>
      </div>
      <p class="card-muted" style="margin-bottom: 1rem;">${escapeHtml(summary)}</p>
      <div class="alert alert-info">
        This module is wired into the navigation shell and will connect to live
        backend/Ollama services when we build <strong>${escapeHtml(phaseLabel)}</strong>.
      </div>
      <ul style="padding-left: 1.25rem; display: grid; gap: 0.4rem; color: var(--text);">
        ${items}
      </ul>
    </div>
  `;
}

export function renderDashboard(state) {
  const { user, profile, trips = [] } = state;
  const displayName = (profile && profile.full_name) || (user && user.username) || "Traveller";
  const missingCount = profile && profile.missing_fields ? profile.missing_fields.length : 0;
  const interests = (profile && profile.preferred_interests) || [];
  const completedCount = trips.filter((t) => t.status === "completed").length;
  const activeCount = trips.length - completedCount;
  const latestTrip = trips[0] || null;

  return `
    <div class="grid grid-3" style="margin-bottom: 1rem;">
      <div class="card">
        <div class="card-muted">Traveller</div>
        <div class="stat-value">${escapeHtml(displayName)}</div>
        <div class="card-muted">${escapeHtml(
          (profile && profile.starting_location)
            ? `Travelling from ${profile.starting_location}`
            : user
            ? user.email
            : ""
        )}</div>
      </div>

      <div class="card">
        <div class="card-muted">Profile Completeness</div>
        <div class="stat-value">${profile && profile.is_complete ? "100%" : `${7 - missingCount}/7`}</div>
        <div class="card-muted">
          ${
            profile && profile.is_complete
              ? "All travel preferences set"
              : `${missingCount} preference field(s) still unset`
          }
        </div>
      </div>

      <div class="card">
        <div class="card-muted">Your Trips</div>
        <div class="stat-value">${trips.length}</div>
        <div class="card-muted">
          ${activeCount} active · ${completedCount} completed
        </div>
      </div>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Your Travel Profile</h2>
          <span class="badge badge-teal">Preferences</span>
        </div>
        <p class="card-muted" style="margin-bottom: 0.75rem;">
          Starting location: <strong>${escapeHtml(
            (profile && profile.starting_location) || "Not set yet"
          )}</strong><br />
          Pace: <strong>${escapeHtml(
            (profile && profile.preferred_pace) || "Not set yet"
          )}</strong> · Budget: <strong>${escapeHtml(
    (profile && profile.budget_preference) || "Not set yet"
  )}</strong>
        </p>
        <div class="chip-list">
          ${
            interests.length
              ? interests.map((i) => `<span class="badge badge-teal">${escapeHtml(i)}</span>`).join("")
              : `<span class="badge">No interests added yet</span>`
          }
        </div>
        <div style="margin-top: 1rem;">
          <a href="#profile" class="btn btn-primary">Edit Traveller Profile</a>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">${latestTrip ? "Latest Trip" : "Start Planning"}</h2>
          <span class="badge">${escapeHtml(latestTrip ? latestTrip.status : "Ready")}</span>
        </div>
        <p class="card-muted" style="margin-bottom: 0.9rem;">
          ${
            latestTrip
              ? `<strong>${escapeHtml(latestTrip.title)}</strong> (${escapeHtml(
                  latestTrip.origin || "Origin unset"
                )} → ${escapeHtml(latestTrip.destination)}, ${escapeHtml(
                  latestTrip.duration_days || "-"
                )} days)`
              : "Chat with AI Travel Assistant or open Trip Planner to create your first personalized itinerary."
          }
        </p>
        <div style="display: flex; flex-wrap: wrap; gap: 0.5rem;">
          <a href="#assistant" class="btn btn-primary">AI Travel Assistant</a>
          <a href="#planner" class="btn btn-secondary">Trip Planner</a>
          ${
            latestTrip
              ? `<a href="#itinerary" class="btn btn-secondary">View Itinerary</a>`
              : `<a href="#discover" class="btn btn-secondary">Discover Places</a>`
          }
        </div>
      </div>
    </div>
  `;
}

export function renderProfile(state) {
  const p = state.profile || {};
  const interestsStr = Array.isArray(p.preferred_interests) ? p.preferred_interests.join(", ") : "";
  const missing = Array.isArray(p.missing_fields) ? p.missing_fields : [];

  return `
    <div class="card" style="max-width: 720px;">
      <div class="card-header">
        <div>
          <h2 class="card-title">Traveller Profile</h2>
          <p class="card-muted">Unknown preferences stay empty until you choose them.</p>
        </div>
        <span class="badge badge-teal">Connected (Phase 4)</span>
      </div>

      ${
        missing.length
          ? `<div class="alert alert-info">Unset fields: <strong>${escapeHtml(
              missing.join(", ")
            )}</strong></div>`
          : `<div class="alert alert-success">Your travel profile is complete.</div>`
      }

      <div id="profile-feedback"></div>

      <form id="profile-form">
        <div class="grid grid-2">
          <div class="form-group">
            <label for="pf-full-name">Full Name</label>
            <input id="pf-full-name" name="full_name" class="form-control" value="${escapeHtml(
              p.full_name || ""
            )}" placeholder="e.g. Arun Kumar" />
          </div>
          <div class="form-group">
            <label for="pf-starting-location">Starting Location</label>
            <input id="pf-starting-location" name="starting_location" class="form-control" value="${escapeHtml(
              p.starting_location || ""
            )}" placeholder="e.g. Chennai" />
          </div>
        </div>

        <div class="form-group">
          <label for="pf-interests">Preferred Travel Interests (comma-separated)</label>
          <input id="pf-interests" name="preferred_interests" class="form-control" value="${escapeHtml(
            interestsStr
          )}" placeholder="e.g. nature, hill_stations, heritage, food" />
        </div>

        <div class="grid grid-2">
          <div class="form-group">
            <label for="pf-pace">Preferred Travel Pace</label>
            <select id="pf-pace" name="preferred_pace" class="form-control">
              <option value="">-- Not set --</option>
              <option value="relaxed" ${p.preferred_pace === "relaxed" ? "selected" : ""}>Relaxed</option>
              <option value="moderate" ${p.preferred_pace === "moderate" ? "selected" : ""}>Moderate</option>
              <option value="fast" ${p.preferred_pace === "fast" ? "selected" : ""}>Fast-paced</option>
            </select>
          </div>
          <div class="form-group">
            <label for="pf-budget">Budget Preference</label>
            <select id="pf-budget" name="budget_preference" class="form-control">
              <option value="">-- Not set --</option>
              <option value="budget" ${p.budget_preference === "budget" ? "selected" : ""}>Budget</option>
              <option value="mid-range" ${p.budget_preference === "mid-range" ? "selected" : ""}>Mid-range</option>
              <option value="luxury" ${p.budget_preference === "luxury" ? "selected" : ""}>Luxury</option>
            </select>
          </div>
        </div>

        <div class="grid grid-2">
          <div class="form-group">
            <label for="pf-accommodation">Accommodation Preference</label>
            <input id="pf-accommodation" name="accommodation_preference" class="form-control" value="${escapeHtml(
              p.accommodation_preference || ""
            )}" placeholder="e.g. homestay, hotel, hostel" />
          </div>
          <div class="form-group">
            <label for="pf-transport">Transport Preference</label>
            <input id="pf-transport" name="transport_preference" class="form-control" value="${escapeHtml(
              p.transport_preference || ""
            )}" placeholder="e.g. train, flight, bus, car" />
          </div>
        </div>

        <button type="submit" class="btn btn-primary">Save Profile</button>
      </form>
    </div>
  `;
}

export function renderAssistant(state) {
  const conversations = state.conversations || [];
  const active = state.activeConversation;
  const messages = active && Array.isArray(active.messages) ? active.messages : [];
  const reqs = (active && active.collected_requirements) || {};
  const missing = (active && active.missing_requirements) || [];

  const convListHtml = conversations.length
    ? conversations
        .map(
          (c) => `
            <div style="display:flex; align-items:stretch; gap:0.4rem;">
              <button type="button" class="chat-conv-item ${
                active && active.id === c.id ? "active" : ""
              }" data-conv-id="${c.id}" style="flex:1;">
                <div>${escapeHtml(c.title)}</div>
                <div class="card-muted" style="font-size: 0.75rem;">Stage: ${escapeHtml(
                  c.current_stage
                )}</div>
              </button>
              <button type="button" class="btn btn-danger-outline btn-sm delete-conv-btn" data-conv-id="${
                c.id
              }" aria-label="Delete conversation">Delete</button>
            </div>`
        )
        .join("")
    : `<p class="card-muted">No conversations yet. Start a new travel chat!</p>`;

  const messagesHtml = messages.length
    ? messages
        .map(
          (m) => `
            <div class="chat-bubble ${m.role === "user" ? "user" : "assistant"}">
              ${escapeHtml(m.content)}
              ${
                m.is_travel_domain === false && m.role === "assistant"
                  ? `<div style="margin-top:0.4rem;"><span class="badge badge-amber">Travel-Domain Guard</span></div>`
                  : ""
              }
            </div>`
        )
        .join("")
    : `<div class="alert alert-info">Ask where you want to travel (for example: <em>"I want to visit Kerala."</em>) and the assistant will guide you step by step without repeating answered questions.</div>`;

  const reqEntries = Object.entries(reqs);
  const reqsHtml = reqEntries.length
    ? reqEntries
        .map(
          ([k, v]) =>
            `<div><strong>${escapeHtml(k)}:</strong> ${escapeHtml(
              Array.isArray(v) ? v.join(", ") : v
            )}</div>`
        )
        .join("")
    : `<div class="card-muted">No requirements collected yet.</div>`;

  return `
    <div class="chat-layout">
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">${escapeHtml(
              active ? active.title : "AI Travel Assistant"
            )}</h2>
            <span class="badge badge-teal">LangGraph + Llama (Phase 7)</span>
          </div>
          <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
            <button id="new-chat-btn" type="button" class="btn btn-secondary btn-sm">+ New Travel Chat</button>
            ${
              active
                ? `<button id="delete-active-chat-btn" type="button" class="btn btn-danger-outline btn-sm" data-conv-id="${active.id}">Delete Chat</button>`
                : ""
            }
          </div>
        </div>

        <div id="chat-error"></div>
        <div id="chat-messages" class="chat-messages">${messagesHtml}</div>

        <form id="chat-form" class="chat-input-row">
          <input
            id="chat-input"
            name="message"
            class="form-control"
            placeholder="e.g. I want to visit Kerala..."
            required
          />
          <button id="chat-send-btn" type="submit" class="btn btn-primary">Send</button>
        </form>
      </div>

      <div style="display: grid; gap: 1rem;">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Collected Trip State</h3>
            <span class="badge">${escapeHtml(
              active ? active.current_stage : "requirement_collection"
            )}</span>
          </div>
          <div style="display: grid; gap: 0.35rem; font-size: 0.88rem; margin-bottom: 0.75rem;">
            ${reqsHtml}
          </div>
          <div class="card-muted" style="font-size: 0.82rem;">
            <strong>Unanswered:</strong> ${
              missing.length ? escapeHtml(missing.join(", ")) : "All core requirements collected!"
            }
          </div>
          ${
            reqs.destination
              ? `<div style="margin-top: 0.75rem;">
                   <button id="convert-chat-trip-btn" type="button" class="btn btn-primary btn-block">
                     Create Trip from This Chat
                   </button>
                 </div>`
              : ""
          }
        </div>

        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Learned Travel Memory</h3>
            <a href="#memory" class="badge badge-teal">Manage</a>
          </div>
          ${
            (state.activeMemories || []).length
              ? `<div class="chip-list">${state.activeMemories
                  .map(
                    (m) =>
                      `<span class="badge ${
                        m.polarity === "positive" ? "badge-teal" : "badge-amber"
                      }">${escapeHtml(m.preference_value)}</span>`
                  )
                  .join("")}</div>`
              : `<p class="card-muted" style="font-size:0.82rem;">No learned memories yet (first-trip baseline).</p>`
          }
        </div>

        <div class="card">
          <h3 class="card-title">Your Conversations</h3>
          <div class="chat-conv-list">${convListHtml}</div>
        </div>
      </div>
    </div>
  `;
}

const PLANNING_STAGES = [
  "requirement_collection",
  "destination_understanding",
  "attraction_selection",
  "transportation_planning",
  "accommodation_planning",
  "day_wise_itinerary_generation",
  "budget_estimation",
  "user_review_and_modifications",
  "final_itinerary_approval",
];

function renderTripSelector(trips, activeTrip) {
  if (!trips.length) {
    return `<div class="alert alert-info">No trips yet. Create one in <strong>Trip Planner</strong> or from <strong>AI Travel Assistant</strong>.</div>`;
  }
  const options = trips
    .map(
      (t) =>
        `<option value="${t.id}" ${activeTrip && activeTrip.id === t.id ? "selected" : ""}>${escapeHtml(
          `${t.title} (${t.status})`
        )}</option>`
    )
    .join("");
  return `
    <div class="form-group" style="max-width: 380px;">
      <label for="active-trip-select">Selected Trip</label>
      <select id="active-trip-select" class="form-control">${options}</select>
    </div>
  `;
}

export function renderDiscover(state) {
  const catalog = state.destinations || [];
  const cards = catalog
    .map(
      (d) => `
      <div class="card">
        <div class="card-header">
          <div>
            <h3 class="card-title">${escapeHtml(d.name)}</h3>
            <div class="card-muted">${escapeHtml(d.region)}</div>
          </div>
          <span class="badge badge-teal">${escapeHtml(d.lat.toFixed(2))}, ${escapeHtml(
        d.lng.toFixed(2)
      )}</span>
        </div>
        <p class="card-muted" style="margin-bottom: 0.6rem;">
          <strong>Highlights:</strong> ${escapeHtml(d.highlights.join(", "))}
        </p>
        <p class="card-muted" style="margin-bottom: 0.6rem;">${escapeHtml(d.typical_pace_note)}</p>
        <div class="chip-list" style="margin-bottom: 0.75rem;">
          ${d.tags.map((tag) => `<span class="badge">${escapeHtml(tag)}</span>`).join("")}
        </div>
        <button type="button" class="btn btn-secondary quick-plan-dest-btn" data-dest="${escapeHtml(
          d.name
        )}">
          Plan Trip to ${escapeHtml(d.name)}
        </button>
      </div>`
    )
    .join("");

  return `
    <div class="card" style="margin-bottom: 1rem;">
      <div class="card-header">
        <div>
          <h2 class="card-title">Destination Discovery & OpenStreetMap Preview</h2>
          <p class="card-muted">Explore destinations and click one to start planning.</p>
        </div>
        <span class="badge badge-teal">Connected (Phase 8)</span>
      </div>
      <div id="discover-map" class="map-box"></div>
    </div>
    <div class="grid grid-2">${cards}</div>
  `;
}

export function renderPlanner(state) {
  const trips = (state.trips || []).filter((t) => t.status === "planning");
  const trip = state.activeTrip && state.activeTrip.status === "planning" ? state.activeTrip : null;
  const activeIdx = trip ? PLANNING_STAGES.indexOf(trip.planning_stage) : -1;
  const stepperHtml = PLANNING_STAGES.map((stage, idx) => {
    const cls = idx < activeIdx ? "done" : idx === activeIdx ? "active" : "";
    return `<span class="stage-pill ${cls}">${idx + 1}. ${escapeHtml(
      stage.replaceAll("_", " ")
    )}</span>`;
  }).join("");

  return `
    <div class="grid grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Create New Trip Plan</h2>
          <span class="badge badge-teal">Module 4</span>
        </div>
        <div id="planner-feedback"></div>
        <form id="create-trip-form">
          <div class="grid grid-2">
            <div class="form-group">
              <label for="tp-destination">Destination</label>
              <input id="tp-destination" name="destination" class="form-control" required placeholder="e.g. Kerala" />
            </div>
            <div class="form-group">
              <label for="tp-origin">Starting Location</label>
              <input id="tp-origin" name="origin" class="form-control" value="${escapeHtml(
                (state.profile && state.profile.starting_location) || ""
              )}" placeholder="e.g. Chennai" />
            </div>
          </div>
          <div class="grid grid-3">
            <div class="form-group">
              <label for="tp-days">Duration (Days)</label>
              <input id="tp-days" name="duration_days" type="number" min="1" max="30" value="4" class="form-control" required />
            </div>
            <div class="form-group">
              <label for="tp-travellers">Travellers</label>
              <input id="tp-travellers" name="travellers_count" type="number" min="1" max="20" value="2" class="form-control" required />
            </div>
            <div class="form-group">
              <label for="tp-budget">Budget (INR)</label>
              <input id="tp-budget" name="budget_amount" type="number" min="0" placeholder="e.g. 20000" class="form-control" />
            </div>
          </div>
          <div class="grid grid-2">
            <div class="form-group">
              <label for="tp-interests">Interests (comma-separated)</label>
              <input id="tp-interests" name="interests" class="form-control" placeholder="e.g. nature, backwaters" />
            </div>
            <div class="form-group">
              <label for="tp-transport">Transport Preference</label>
              <input id="tp-transport" name="transport_preference" class="form-control" placeholder="e.g. train, car" />
            </div>
          </div>
          <button type="submit" class="btn btn-primary">Create Trip</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">9-Stage Guided Workflow</h2>
          <span class="badge">${escapeHtml(trip ? trip.status : "none")}</span>
        </div>
        ${renderTripSelector(trips, trip)}
        ${
          trip
            ? `
          <div class="stage-stepper">${stepperHtml}</div>
          <p class="card-muted" style="margin-bottom: 0.9rem;">
            <strong>${escapeHtml(trip.destination)}</strong> · ${escapeHtml(
                trip.duration_days
              )} day(s) · Travellers: ${escapeHtml(trip.travellers_count)}
          </p>
          <div class="form-group">
            <label for="generate-note-input">Optional Guidance for Llama (preferences or alternatives)</label>
            <input id="generate-note-input" class="form-control" placeholder="e.g. Keep travel legs short and relaxed" />
          </div>
          ${
            (state.activeMemories || []).length
              ? `<div class="alert alert-info" style="margin-bottom:0.85rem;">
                   <strong>Adapting using ${(state.activeMemories || []).length} learned preference(s):</strong>
                   ${escapeHtml(
                     (state.activeMemories || []).map((m) => m.preference_value).join("; ")
                   )}
                   <div style="margin-top:0.45rem;">
                     <label style="display:inline-flex; align-items:center; gap:0.4rem; cursor:pointer;">
                       <input id="override-memories-checkbox" type="checkbox" />
                       Override old preferences for this trip
                     </label>
                   </div>
                 </div>`
              : ""
          }
          <div style="display: flex; flex-wrap: wrap; gap: 0.5rem;">
            <button id="generate-itinerary-btn" type="button" class="btn btn-primary">
              Generate AI Itinerary (Llama)
            </button>
            <button id="advance-stage-btn" type="button" class="btn btn-secondary">
              Accept / Advance Stage
            </button>
            <button id="reject-stage-btn" type="button" class="btn btn-secondary">
              Request Alternatives
            </button>
            <a href="#itinerary" class="btn btn-secondary">Open Itinerary View</a>
            <button id="delete-selected-trip-btn" type="button" class="btn btn-danger-outline">
              Delete Trip
            </button>
          </div>
        `
            : ""
        }
      </div>
    </div>
  `;
}

export function renderItinerary(state) {
  const isInspectingHistory = Boolean(state.historyInspectTripId);
  const planningTrips = (state.trips || []).filter((t) => t.status === "planning");
  const trip = isInspectingHistory
    ? state.activeTrip
    : state.activeTrip && state.activeTrip.status === "planning"
    ? state.activeTrip
    : null;
  const it = trip && trip.active_itinerary;
  const versions = state.itineraryVersions || [];

  if (!trip) {
    return `
      <div class="card">
        <h2 class="card-title">Active Planning Itinerary</h2>
        <div class="alert alert-info" style="margin-top:0.85rem;">
          No trip is currently in planning. Approved and completed trips are kept in
          <a href="#history"><strong>History</strong></a> and only open here when you click
          <strong>View Itinerary</strong> from History.
        </div>
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
          <a href="#planner" class="btn btn-primary">Plan a New Trip</a>
          <a href="#history" class="btn btn-secondary">View Previous Trips in History</a>
        </div>
      </div>
    `;
  }

  const dayCards =
    it && Array.isArray(it.day_plans)
      ? it.day_plans
          .map(
            (d, idx) => `
        <div class="day-card" data-day-idx="${idx}">
          <div class="card-header">
            <div>
              <strong>Day ${escapeHtml(d.day_number)}: ${escapeHtml(d.destination)}</strong>
              <div class="card-muted" style="font-size:0.82rem;">Travel time: ${escapeHtml(
                d.approx_travel_time
              )} · Rest: ${escapeHtml(d.rest_periods)}</div>
            </div>
            <span class="badge badge-teal">Est. ${escapeHtml(trip.currency)} ${escapeHtml(
              d.estimated_expenses
            )}</span>
          </div>
          <div class="grid grid-2">
            <div class="form-group">
              <label>Destination</label>
              <input class="form-control day-dest-input" value="${escapeHtml(d.destination)}" />
            </div>
            <div class="form-group">
              <label>Estimated Expense (${escapeHtml(trip.currency)})</label>
              <input type="number" min="0" class="form-control day-cost-input" value="${escapeHtml(
                d.estimated_expenses
              )}" />
            </div>
          </div>
          <div class="grid grid-2">
            <div class="form-group">
              <label>Places to Visit (comma-separated)</label>
              <input class="form-control day-places-input" value="${escapeHtml(
                (d.places_to_visit || []).join(", ")
              )}" />
            </div>
            <div class="form-group">
              <label>Activities (comma-separated — reorder or edit)</label>
              <input class="form-control day-activities-input" value="${escapeHtml(
                (d.activities || []).join(", ")
              )}" />
            </div>
          </div>
          <div style="display: flex; flex-wrap: wrap; gap: 0.45rem;">
            <button type="button" class="btn btn-secondary move-day-up-btn" data-idx="${idx}">Move Up</button>
            <button type="button" class="btn btn-secondary move-day-down-btn" data-idx="${idx}">Move Down</button>
            <button type="button" class="btn btn-secondary regen-day-btn" data-day="${d.day_number}">
              Regenerate Day ${d.day_number} (Llama)
            </button>
            <button type="button" class="btn btn-danger-outline remove-day-btn" data-idx="${idx}">
              Remove Day
            </button>
          </div>
        </div>`
          )
          .join("")
      : `<div class="alert alert-info">No itinerary generated yet for this trip. Go to <strong>Trip Planner</strong> and click <strong>Generate AI Itinerary (Llama)</strong>.</div>`;

  const versionItems = versions
    .map(
      (v) =>
        `<li style="display:flex; align-items:center; justify-content:space-between; gap:0.5rem;">
           <span><strong>v${escapeHtml(v.version)}</strong> — ${escapeHtml(v.title)} (${
          v.is_active_version ? "Active" : "Saved history"
        }${v.is_approved ? ", Approved" : ""}) · Est. ${escapeHtml(
          v.total_estimated_cost ?? 0
        )}</span>
           <button type="button" class="btn btn-danger-outline btn-sm delete-itinerary-version-btn" data-itinerary-id="${
             v.id
           }">Delete</button>
         </li>`
    )
    .join("");

  return `
    <div class="card" style="margin-bottom: 1rem;">
      <div class="card-header">
        <div>
          <h2 class="card-title">${escapeHtml(it ? it.title : trip.title)}</h2>
          <p class="card-muted">${escapeHtml(it ? it.summary : "Generate an itinerary to begin editing.")}</p>
        </div>
        <span class="badge ${it && it.is_approved ? "badge-teal" : "badge-amber"}">
          ${it ? `v${it.version} · ${it.is_approved ? "Approved" : "Draft"}` : "No version"}
        </span>
      </div>

      ${
        isInspectingHistory
          ? `<div class="alert alert-info" style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:0.5rem;">
               <span>Viewing previous <strong>${escapeHtml(trip.status)}</strong> trip opened from History.</span>
               <div style="display:flex; gap:0.5rem;">
                 <a href="#history" class="btn btn-secondary btn-sm">Back to History</a>
                 <button id="exit-history-inspect-btn" type="button" class="btn btn-primary btn-sm">Return to Active Planning</button>
               </div>
             </div>`
          : renderTripSelector(planningTrips, trip)
      }
      <div id="itinerary-feedback"></div>

      ${
        it
          ? `
        <div class="alert alert-info">
          <strong>Why this plan:</strong> ${escapeHtml(it.rationale || "-")}<br />
          <strong>Total Estimated Cost:</strong> ${escapeHtml(trip.currency)} ${escapeHtml(
              it.total_estimated_cost ?? 0
            )}<br />
          <small>${escapeHtml(it.cost_notes || "")}</small>
        </div>

        <div id="itinerary-days-container">${dayCards}</div>

        <div style="display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.75rem;">
          <button id="add-day-btn" type="button" class="btn btn-secondary">+ Add Destination Day</button>
          <button id="save-itinerary-btn" type="button" class="btn btn-primary">Save Edits as New Version</button>
          <button id="approve-itinerary-btn" type="button" class="btn btn-primary">Approve Final Itinerary</button>
          <button id="delete-active-itinerary-btn" type="button" class="btn btn-danger-outline" data-itinerary-id="${
            it.id
          }">Delete This Itinerary</button>
        </div>
      `
          : ""
      }
    </div>

    <div class="grid grid-2">
      <div class="card">
        <h3 class="card-title">Version History</h3>
        <ul style="padding-left: 1.2rem; margin-top: 0.6rem; display: grid; gap: 0.35rem;">
          ${versionItems || "<li class='card-muted'>No versions saved yet.</li>"}
        </ul>
      </div>
      <div class="card">
        <h3 class="card-title">Destination Map (OpenStreetMap)</h3>
        <div id="itinerary-map" class="map-box"></div>
      </div>
    </div>
  `;
}

export function renderBudget(state) {
  const trips = (state.trips || []).filter((t) => t.status === "planning");
  const trip = state.activeTrip && state.activeTrip.status === "planning" ? state.activeTrip : null;
  const it = trip && trip.active_itinerary;

  if (!trip) {
    return `
      <div class="card">
        <h2 class="card-title">Budget Planner</h2>
        <div class="alert alert-info" style="margin-top:0.85rem;">
          No trip is currently in planning. Create a new trip in <a href="#planner"><strong>Planner</strong></a> or view past trip budgets in <a href="#history"><strong>History</strong></a>.
        </div>
      </div>
    `;
  }

  const totalEst = it ? Number(it.total_estimated_cost || 0) : 0;
  const budgetAmt = trip.budget_amount !== null && trip.budget_amount !== undefined ? Number(trip.budget_amount) : null;
  const diff = budgetAmt !== null ? budgetAmt - totalEst : null;

  const rows =
    it && Array.isArray(it.day_plans)
      ? it.day_plans
          .map(
            (d) =>
              `<tr>
                <td style="padding:0.5rem; border-bottom:1px solid var(--border);">Day ${escapeHtml(d.day_number)}</td>
                <td style="padding:0.5rem; border-bottom:1px solid var(--border);">${escapeHtml(d.destination)}</td>
                <td style="padding:0.5rem; border-bottom:1px solid var(--border);">${escapeHtml(trip.currency)} ${escapeHtml(d.estimated_expenses)}</td>
              </tr>`
          )
          .join("")
      : "";

  return `
    <div class="card" style="max-width: 780px;">
      <div class="card-header">
        <h2 class="card-title">Budget Planner</h2>
        <span class="badge badge-amber">Estimated Costs Only</span>
      </div>
      ${renderTripSelector(trips, trip)}
      <div id="budget-feedback"></div>
      <div class="alert alert-info">
        Estimated costs are planning approximations generated for guidance, not verified live booking prices.
      </div>
      <div class="grid grid-3" style="margin-bottom: 1rem;">
        <div class="card">
          <div class="card-muted">Target Budget</div>
          <div class="stat-value">${budgetAmt !== null ? `${escapeHtml(trip.currency)} ${budgetAmt}` : "Not set"}</div>
        </div>
        <div class="card">
          <div class="card-muted">Itinerary Estimate</div>
          <div class="stat-value">${escapeHtml(trip.currency)} ${totalEst}</div>
        </div>
        <div class="card">
          <div class="card-muted">Remaining Buffer</div>
          <div class="stat-value">${diff !== null ? `${escapeHtml(trip.currency)} ${diff}` : "-"}</div>
        </div>
      </div>

      <form id="budget-update-form" style="display:flex; gap:0.6rem; align-items:end; margin-bottom:1rem;">
        <div class="form-group" style="margin-bottom:0; flex:1;">
          <label for="new-budget-input">Update Trip Budget (${escapeHtml(trip.currency)})</label>
          <input id="new-budget-input" type="number" min="0" class="form-control" value="${
            budgetAmt !== null ? budgetAmt : ""
          }" required />
        </div>
        <button type="submit" class="btn btn-primary">Save Budget</button>
      </form>

      ${
        rows
          ? `<table style="width:100%; border-collapse:collapse; text-align:left;">
               <thead>
                 <tr>
                   <th style="padding:0.5rem; border-bottom:1px solid var(--border);">Day</th>
                   <th style="padding:0.5rem; border-bottom:1px solid var(--border);">Destination</th>
                   <th style="padding:0.5rem; border-bottom:1px solid var(--border);">Estimated Expense</th>
                 </tr>
               </thead>
               <tbody>${rows}</tbody>
             </table>`
          : `<p class="card-muted">Generate an itinerary to inspect day-wise expenses.</p>`
      }
    </div>
  `;
}

export function renderFeedback(state) {
  const trips = state.trips || [];
  const completedTrips = trips.filter((t) => t.status === "completed");
  const feedbackList = state.feedbackEntries || [];

  const tripOptions = completedTrips
    .map(
      (t) =>
        `<option value="${t.id}">${escapeHtml(t.title)} (${escapeHtml(t.destination)})</option>`
    )
    .join("");

  const historyCards = feedbackList.length
    ? feedbackList
        .map(
          (fb) => `
        <div class="day-card">
          <div class="card-header">
            <div>
              <strong>${escapeHtml(fb.trip_title || `Trip #${fb.trip_id}`)}</strong>
              <div class="card-muted">${escapeHtml(fb.trip_destination || "")} · Rating: ${escapeHtml(
            fb.overall_rating
          )}/5</div>
            </div>
            <button type="button" class="btn btn-danger-outline btn-sm delete-feedback-btn" data-fb-id="${
              fb.id
            }">Delete</button>
          </div>
          <div class="card-muted" style="font-size:0.86rem; display:grid; gap:0.25rem;">
            <div><strong>Enjoyed places:</strong> ${escapeHtml(
              (fb.enjoyed_places || []).join(", ") || "-"
            )}</div>
            <div><strong>Disliked activities:</strong> ${escapeHtml(
              (fb.disliked_activities || []).join(", ") || "-"
            )}</div>
            <div>
              <strong>Journey tiring:</strong> ${
                fb.journey_tiring === null ? "-" : fb.journey_tiring ? "Yes" : "No"
              } ·
              <strong>Too busy:</strong> ${
                fb.itinerary_too_busy === null ? "-" : fb.itinerary_too_busy ? "Yes" : "No"
              } ·
              <strong>Budget realistic:</strong> ${
                fb.budget_realistic === null ? "-" : fb.budget_realistic ? "Yes" : "No"
              } ·
              <strong>Stay satisfactory:</strong> ${
                fb.accommodation_satisfactory === null
                  ? "-"
                  : fb.accommodation_satisfactory
                  ? "Yes"
                  : "No"
              }
            </div>
            <div><strong>Change next time:</strong> ${escapeHtml(fb.preferred_changes || "-")}</div>
            ${
              fb.free_text_notes
                ? `<div><strong>Notes:</strong> ${escapeHtml(fb.free_text_notes)}</div>`
                : ""
            }
          </div>
        </div>`
        )
        .join("")
    : `<p class="card-muted">No post-trip feedback submitted yet.</p>`;

  return `
    <div class="grid grid-2">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Submit Post-Trip Feedback</h2>
          <span class="badge badge-teal">Module 6</span>
        </div>
        <div id="feedback-form-alert"></div>
        ${
          completedTrips.length
            ? `
          <form id="feedback-form">
            <div class="grid grid-2">
              <div class="form-group">
                <label for="fb-trip-id">Completed Trip</label>
                <select id="fb-trip-id" name="trip_id" class="form-control" required>
                  ${tripOptions}
                </select>
              </div>
              <div class="form-group">
                <label for="fb-rating">Overall Rating (1 to 5)</label>
                <select id="fb-rating" name="overall_rating" class="form-control" required>
                  <option value="5">5 — Excellent</option>
                  <option value="4" selected>4 — Good</option>
                  <option value="3">3 — Okay</option>
                  <option value="2">2 — Disappointing</option>
                  <option value="1">1 — Poor</option>
                </select>
              </div>
            </div>

            <div class="form-group">
              <label for="fb-enjoyed">Which places did you enjoy? (comma-separated)</label>
              <input id="fb-enjoyed" name="enjoyed_places" class="form-control" placeholder="e.g. Munnar tea gardens, Alleppey backwaters" />
            </div>

            <div class="form-group">
              <label for="fb-disliked">Which activities did you dislike? (comma-separated)</label>
              <input id="fb-disliked" name="disliked_activities" class="form-control" placeholder="e.g. Long bus transfers, crowded market" />
            </div>

            <div class="grid grid-2">
              <div class="form-group">
                <label for="fb-tiring">Was the journey tiring?</label>
                <select id="fb-tiring" name="journey_tiring" class="form-control">
                  <option value="">-- Select --</option>
                  <option value="true">Yes, it was tiring</option>
                  <option value="false">No, comfortable</option>
                </select>
              </div>
              <div class="form-group">
                <label for="fb-busy">Was the itinerary too busy?</label>
                <select id="fb-busy" name="itinerary_too_busy" class="form-control">
                  <option value="">-- Select --</option>
                  <option value="true">Yes, too busy</option>
                  <option value="false">No, well-paced</option>
                </select>
              </div>
            </div>

            <div class="grid grid-2">
              <div class="form-group">
                <label for="fb-budget">Was the budget realistic?</label>
                <select id="fb-budget" name="budget_realistic" class="form-control">
                  <option value="">-- Select --</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </select>
              </div>
              <div class="form-group">
                <label for="fb-stay">Was the accommodation satisfactory?</label>
                <select id="fb-stay" name="accommodation_satisfactory" class="form-control">
                  <option value="">-- Select --</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </select>
              </div>
            </div>

            <div class="form-group">
              <label for="fb-changes">What would you prefer to change next time?</label>
              <input id="fb-changes" name="preferred_changes" class="form-control" placeholder="e.g. Fewer destinations and shorter journeys" />
            </div>

            <div class="form-group">
              <label for="fb-notes">Additional Notes</label>
              <textarea id="fb-notes" name="free_text_notes" rows="3" class="form-control" placeholder="Any extra reflections from your trip..."></textarea>
            </div>

            <button type="submit" class="btn btn-primary">Submit Feedback</button>
          </form>
        `
            : `
          <div class="alert alert-info">
            Only <strong>completed trips</strong> can submit post-trip feedback as real experience evidence.
            Go to <a href="#history"><strong>History</strong></a> and click <strong>Mark Trip Completed</strong> on a trip first.
          </div>
          <a href="#history" class="btn btn-secondary">Go to Trip History</a>
        `
        }
      </div>

      <div class="card">
        <div class="card-header">
          <h2 class="card-title">Submitted Feedback History</h2>
          <span class="badge">${feedbackList.length}</span>
        </div>
        ${historyCards}
      </div>
    </div>
  `;
}

export function renderHistory(state) {
  const trips = state.trips || [];
  const feedbackList = state.feedbackEntries || [];
  if (!trips.length) {
    return `
      <div class="card">
        <h2 class="card-title">Trip History</h2>
        <p class="card-muted" style="margin-top:0.5rem;">No trips recorded yet. Start a plan in Trip Planner or AI Travel Assistant.</p>
      </div>
    `;
  }

  const cards = trips
    .map((t) => {
      const tripFeedback = feedbackList.filter((fb) => fb.trip_id === t.id);
      const fbSummary = tripFeedback.length
        ? `<div class="card-muted" style="margin-bottom:0.65rem; font-size:0.84rem;">
             Feedback submitted: <strong>${tripFeedback[0].overall_rating}/5</strong>${
            tripFeedback[0].preferred_changes
              ? ` · "${escapeHtml(tripFeedback[0].preferred_changes)}"`
              : ""
          }
           </div>`
        : "";
      return `
      <div class="card" style="margin-bottom: 0.85rem;">
        <div class="card-header">
          <div>
            <h3 class="card-title">${escapeHtml(t.title)}</h3>
            <div class="card-muted">
              ${escapeHtml(t.origin || "Origin unset")} → ${escapeHtml(t.destination)} · ${escapeHtml(
        t.duration_days || "-"
      )} day(s) · Budget: ${
        t.budget_amount !== null && t.budget_amount !== undefined
          ? `${escapeHtml(t.currency)} ${escapeHtml(t.budget_amount)}`
          : "Flexible"
      }
            </div>
          </div>
          <span class="badge ${t.status === "completed" ? "badge-teal" : "badge-amber"}">${escapeHtml(
        t.status
      )}</span>
        </div>
        ${fbSummary}
        <div style="display:flex; flex-wrap:wrap; gap:0.5rem;">
          <button type="button" class="btn btn-secondary open-trip-itinerary-btn" data-trip-id="${t.id}">
            View Itinerary
          </button>
          ${
            t.status !== "completed"
              ? `<button type="button" class="btn btn-primary mark-trip-completed-btn" data-trip-id="${t.id}">
                   Mark Trip Completed
                 </button>`
              : `<a href="#feedback" class="btn btn-secondary">Give Post-Trip Feedback</a>`
          }
          <button type="button" class="btn btn-danger-outline delete-trip-btn" data-trip-id="${t.id}">
            Delete Trip
          </button>
        </div>
      </div>`;
    })
    .join("");

  return `
    <div>
      <div id="history-feedback"></div>
      ${cards}
    </div>
  `;
}

function renderMemoryItemCard(mem) {
  return `
    <div class="day-card" data-mem-id="${mem.id}">
      <div class="card-header">
        <div>
          <strong>${escapeHtml(mem.preference_value)}</strong>
          <div class="card-muted" style="font-size:0.8rem;">
            Category: <strong>${escapeHtml(mem.preference_category)}</strong> · Confidence: ${Math.round(
    mem.confidence * 100
  )}%
            ${
              mem.source_trip_title
                ? ` · Learned from: ${escapeHtml(mem.source_trip_title)}`
                : " · Manual preference"
            }
          </div>
        </div>
        <span class="badge ${mem.is_active ? "badge-teal" : "badge-amber"}">
          ${mem.is_active ? "Active" : "Paused"}
        </span>
      </div>
      <div style="display:flex; flex-wrap:wrap; gap:0.45rem;">
        <button type="button" class="btn btn-secondary btn-sm toggle-memory-btn" data-mem-id="${
          mem.id
        }" data-next-active="${!mem.is_active}">
          ${mem.is_active ? "Pause / Override" : "Activate"}
        </button>
        <button type="button" class="btn btn-secondary btn-sm edit-memory-btn" data-mem-id="${
          mem.id
        }" data-current-val="${escapeHtml(mem.preference_value)}">
          Edit
        </button>
        <button type="button" class="btn btn-danger-outline btn-sm delete-memory-btn" data-mem-id="${
          mem.id
        }">
          Delete
        </button>
      </div>
    </div>
  `;
}

export function renderMemory(state) {
  const dash = state.memoryDashboard;
  if (!dash) {
    return `<div class="card"><p class="card-muted">Loading Travel Memory Dashboard...</p></div>`;
  }

  const posHtml = dash.positive_memories.length
    ? dash.positive_memories.map(renderMemoryItemCard).join("")
    : `<p class="card-muted">No positive preferences learned yet.</p>`;

  const negHtml = dash.negative_memories.length
    ? dash.negative_memories.map(renderMemoryItemCard).join("")
    : `<p class="card-muted">No negative preferences learned yet.</p>`;

  const compHtml = dash.adaptation_comparisons.length
    ? dash.adaptation_comparisons
        .map(
          (c) => `
        <div class="day-card">
          <strong>${escapeHtml(c.trip_title)}</strong> (${escapeHtml(c.destination)} · ${escapeHtml(
            c.status
          )})
          <div class="card-muted" style="margin-top:0.25rem;">${escapeHtml(
            c.rationale || "No rationale recorded."
          )}</div>
        </div>`
        )
        .join("")
    : `<p class="card-muted">Generate itineraries across trips to compare how recommendations adapt.</p>`;

  return `
    <div class="grid grid-3" style="margin-bottom: 1rem;">
      <div class="card">
        <div class="card-muted">Learned Preferences</div>
        <div class="stat-value">${dash.total_memories}</div>
        <div class="card-muted">${dash.active_memories_count} active for future trips</div>
      </div>
      <div class="card">
        <div class="card-muted">Positive / Negative</div>
        <div class="stat-value">${dash.positive_memories.length} / ${dash.negative_memories.length}</div>
        <div class="card-muted">Extracted from completed trips only</div>
      </div>
      <div class="card">
        <div class="card-muted">Completed Trips</div>
        <div class="stat-value">${dash.completed_trips_count}</div>
        <div class="card-muted">${dash.feedback_history.length} feedback record(s)</div>
      </div>
    </div>

    <div class="card" style="margin-bottom: 1rem;">
      <div class="card-header">
        <div>
          <h2 class="card-title">Manage Persistent Travel Memory</h2>
          <p class="card-muted">View, correct, pause, or delete learned preferences. One-time destinations and dates are never stored permanently.</p>
        </div>
        <button id="sync-memories-btn" type="button" class="btn btn-primary btn-sm">
          Sync from Completed Feedback
        </button>
      </div>
      <div id="memory-feedback"></div>
      <form id="add-memory-form" class="grid grid-3" style="align-items:end; margin-top:0.5rem;">
        <div class="form-group" style="margin-bottom:0;">
          <label for="mem-category">Category</label>
          <input id="mem-category" name="preference_category" class="form-control" placeholder="e.g. pace, crowd_level" required />
        </div>
        <div class="form-group" style="margin-bottom:0;">
          <label for="mem-value">Preference</label>
          <input id="mem-value" name="preference_value" class="form-control" placeholder="e.g. prefers relaxed itineraries" required />
        </div>
        <div style="display:flex; gap:0.5rem;">
          <select name="polarity" class="form-control" style="flex:1;">
            <option value="positive">Positive</option>
            <option value="negative">Negative</option>
          </select>
          <button type="submit" class="btn btn-secondary">Add</button>
        </div>
      </form>
    </div>

    <div class="grid grid-2" style="margin-bottom: 1rem;">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Positive Preferences</h3>
          <span class="badge badge-teal">${dash.positive_memories.length}</span>
        </div>
        ${posHtml}
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Negative Preferences</h3>
          <span class="badge badge-amber">${dash.negative_memories.length}</span>
        </div>
        ${negHtml}
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Recommendation Rationale Across Trips</h3>
        <span class="badge">Transparency</span>
      </div>
      ${compHtml}
    </div>
  `;
}

export const PAGE_DEFINITIONS = {
  dashboard: { title: "Dashboard", render: renderDashboard },
  assistant: { title: "AI Travel Assistant", render: renderAssistant },
  discover: { title: "Destination Discovery", render: renderDiscover },
  planner: { title: "Trip Planner", render: renderPlanner },
  itinerary: { title: "Itinerary View", render: renderItinerary },
  budget: { title: "Budget Planner", render: renderBudget },
  feedback: { title: "Feedback Page", render: renderFeedback },
  memory: { title: "Travel Memory Dashboard", render: renderMemory },
  history: { title: "Trip History", render: renderHistory },
  profile: { title: "Traveller Profile", render: renderProfile },
};
