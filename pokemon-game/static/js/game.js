// ===========================================================
// game.js - the browser side of the game.
//
// The idea is simple:
//   1. Ask Flask for the game state (JSON) using fetch().
//   2. Build HTML from that state and put it on the page.
//   3. When the player clicks something, send it to Flask,
//      get the NEW state back, and draw the page again.
//
// The same file is used by the teams page and the battle page.
// The last lines decide which part to run.
// ===========================================================


// ---------- Shared helpers ----------

// A little Poké Ball picture, shown when a Pokémon has no image
const PLACEHOLDER_IMAGE = "data:image/svg+xml," + encodeURIComponent(
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">' +
  '<circle cx="50" cy="50" r="46" fill="#fff" stroke="#222" stroke-width="5"/>' +
  '<path d="M4 50 A46 46 0 0 1 96 50 Z" fill="#ee4b4b" stroke="#222" stroke-width="5"/>' +
  '<circle cx="50" cy="50" r="12" fill="#fff" stroke="#222" stroke-width="5"/></svg>'
);

// Makes text safe to put inside HTML (team names are typed by players!)
function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Sends a request to Flask and returns the answer as an object:
// { ok: true/false, message: "...", state: {...} }
async function sendRequest(url, method, body) {
  try {
    const options = { method: method, headers: { "Content-Type": "application/json" } };
    if (body) {
      options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    return await response.json();
  } catch (error) {
    return { ok: false, message: "Could not talk to the server. Is app.py still running?", state: null };
  }
}

// Shows a message at the top of the page. kind = "success", "error" or "info"
function showMessage(text, kind) {
  const box = document.getElementById("message");
  box.textContent = text;
  box.className = "message " + kind;
}

function pokemonImageHtml(pokemon) {
  const source = pokemon.image || PLACEHOLDER_IMAGE;
  // onerror: if the picture fails to load, show the Poké Ball instead
  return `<img src="${escapeHtml(source)}" alt="${escapeHtml(pokemon.name)}"
               onerror="this.onerror=null; this.src=PLACEHOLDER_IMAGE;">`;
}

function typeBadgesHtml(types) {
  let html = "";
  for (const type of types) {
    html += `<span class="type type-${escapeHtml(type)}">${escapeHtml(type)}</span>`;
  }
  return html;
}

// Just the colored bar
function hpBarHtml(current, max) {
  const percent = Math.round((current / max) * 100);
  let colorClass = "";
  if (percent <= 25) {
    colorClass = "low";
  } else if (percent <= 50) {
    colorClass = "medium";
  }
  return `<div class="hp-bar"><div class="hp-fill ${colorClass}" style="width:${percent}%"></div></div>`;
}

// The bar plus the text "35 / 78 HP"
function hpBarWithTextHtml(current, max) {
  return hpBarHtml(current, max) + `<div class="hp-text">${current} / ${max} HP</div>`;
}

// The full Pokémon card (used on the teams page)
function cardHtml(pokemon, footerHtml) {
  return `
    <div class="card">
      ${pokemonImageHtml(pokemon)}
      <h3>${escapeHtml(pokemon.name)}</h3>
      <div>${typeBadgesHtml(pokemon.types)}</div>
      <div class="stats">
        <span>HP ${pokemon.hp}</span>
        <span>Attack ${pokemon.attack}</span>
        <span>Defense ${pokemon.defense}</span>
        <span>Speed ${pokemon.speed}</span>
      </div>
      ${footerHtml || ""}
    </div>`;
}


// ===========================================================
// TEAMS PAGE
// ===========================================================

let teamsState = null; // the latest game state from the server

function startTeamsPage() {
  const container = document.getElementById("teams-container");
  container.addEventListener("submit", handleTeamFormSubmit);
  container.addEventListener("click", handleRemoveClick);
  document.getElementById("start-battle-button").addEventListener("click", handleStartBattle);
  document.getElementById("reset-button").addEventListener("click", handleReset);
  loadTeamsState();
}

async function loadTeamsState() {
  const result = await sendRequest("/api/state", "GET");
  if (result.state) {
    teamsState = result.state;
    renderTeams();
  } else {
    showMessage(result.message, "error");
  }
}

// Shows the server's message and, if it worked, redraws the page
function applyTeamsResult(result) {
  showMessage(result.message, result.ok ? "success" : "error");
  if (result.ok && result.state) {
    teamsState = result.state;
    renderTeams();
  }
}

// Draws the 3 team panels
function renderTeams() {
  const locked = teamsState.battle !== null; // a battle is already running
  const disabled = locked ? "disabled" : "";
  let html = "";

  teamsState.teams.forEach(function (team, index) {
    const isFull = team.pokemon.length >= teamsState.max_team_size;

    // One card per Pokémon, each with a Remove button
    let cards = "";
    team.pokemon.forEach(function (pokemon, pokemonIndex) {
      const removeButton = `<button class="btn btn-small btn-danger" data-action="remove"
                              data-team="${index}" data-pokemon="${pokemonIndex}" ${disabled}>Remove</button>`;
      cards += cardHtml(pokemon, removeButton);
    });
    // Empty slots show how many Pokémon are still missing
    for (let slot = team.pokemon.length; slot < teamsState.max_team_size; slot++) {
      cards += '<div class="card card-empty">Empty slot</div>';
    }

    html += `
      <section class="team-panel team-${index}">
        <div class="team-header">
          <form class="inline-form" data-action="save-name" data-team="${index}">
            <label>Team ${index + 1} name</label>
            <input type="text" value="${escapeHtml(team.name)}" maxlength="20" required ${disabled}>
            <button class="btn btn-small" ${disabled}>Save name</button>
          </form>
          <div class="power" title="Team power = HP + Attack + Defense + Speed of all Pokémon">
            Team power: <strong>${team.power}</strong> &nbsp;|&nbsp;
            ${team.pokemon.length}/${teamsState.max_team_size} Pokémon
          </div>
        </div>

        <form class="inline-form" data-action="add-pokemon" data-team="${index}">
          <input type="text" placeholder="Pokémon name, e.g. pikachu" maxlength="30" required
                 ${isFull || locked ? "disabled" : ""}>
          <button class="btn btn-primary btn-small" ${isFull || locked ? "disabled" : ""}>Add Pokémon</button>
        </form>

        <div class="cards">${cards}</div>
      </section>`;
  });

  document.getElementById("teams-container").innerHTML = html;

  // Update the big "Start battle" button
  const startButton = document.getElementById("start-battle-button");
  const hint = document.getElementById("ready-hint");
  if (locked) {
    startButton.textContent = "Go to the battle";
    startButton.disabled = false;
    hint.textContent = "A battle is already in progress. Press Reset game to start over.";
  } else {
    startButton.textContent = "Start battle";
    startButton.disabled = !teamsState.all_ready;
    hint.textContent = teamsState.all_ready ? "" : "Every team needs 5 Pokémon before the battle can start.";
  }
}

// A form was submitted: either "save team name" or "add Pokémon"
async function handleTeamFormSubmit(event) {
  event.preventDefault(); // stop the browser from reloading the page
  const form = event.target;
  const teamIndex = form.dataset.team;
  const input = form.querySelector("input");
  const button = form.querySelector("button");
  const action = form.dataset.action;
  let result;

  if (action === "save-name") {
    result = await sendRequest(`/api/team/${teamIndex}/name`, "POST", { name: input.value });
  } else {
    // Asking the internet can take a second, so we tell the player
    showMessage("Looking up " + input.value + "...", "info");
    button.disabled = true;
    result = await sendRequest(`/api/team/${teamIndex}/pokemon`, "POST", { name: input.value });
    button.disabled = false;
  }

  applyTeamsResult(result);

  // After adding a Pokémon, put the cursor back so the player can type the next one
  if (action === "add-pokemon" && result.ok) {
    const nextInput = document.querySelector(`form[data-action="add-pokemon"][data-team="${teamIndex}"] input`);
    if (nextInput && !nextInput.disabled) {
      nextInput.focus();
    }
  }
}

// A "Remove" button was clicked
async function handleRemoveClick(event) {
  const button = event.target.closest("button[data-action='remove']");
  if (!button) {
    return;
  }
  const url = `/api/team/${button.dataset.team}/pokemon/${button.dataset.pokemon}`;
  const result = await sendRequest(url, "DELETE");
  applyTeamsResult(result);
}

async function handleStartBattle() {
  if (teamsState.battle === null) {
    const result = await sendRequest("/api/battle/start", "POST");
    if (!result.ok) {
      showMessage(result.message, "error");
      return;
    }
  }
  window.location.href = "/battle";
}

// Used by the teams page AND the battle page ("Reset game" / "New game")
async function handleReset() {
  if (!confirm("Start a new game? All teams will be erased.")) {
    return;
  }
  const result = await sendRequest("/api/reset", "POST");
  if (result.ok) {
    window.location.href = "/teams";
  } else {
    showMessage(result.message, "error");
  }
}


// ===========================================================
// BATTLE PAGE
// ===========================================================

let battleState = null;

function startBattlePage() {
  document.getElementById("actions").addEventListener("click", handleActionClick);
  document.getElementById("reset-button").addEventListener("click", handleReset);
  document.getElementById("play-again-button").addEventListener("click", handleReset);
  document.getElementById("close-overlay-button").addEventListener("click", function () {
    document.getElementById("winner-overlay").classList.add("hidden");
  });
  loadBattleState();
}

async function loadBattleState() {
  const result = await sendRequest("/api/state", "GET");
  if (result.state) {
    battleState = result.state;
    renderBattle();
  } else {
    showMessage(result.message, "error");
  }
}

// Draws everything on the battle page
function renderBattle() {
  if (battleState.battle === null) {
    window.location.href = "/teams"; // no battle yet
    return;
  }
  renderTurnBanner();
  renderBattleTeams();
  renderActions();
  renderLog();
  renderWinner();
}

function renderTurnBanner() {
  const battle = battleState.battle;
  const banner = document.getElementById("turn-banner");

  if (battle.winner !== null) {
    banner.className = "turn-banner team-" + battle.winner;
    banner.textContent = battleState.teams[battle.winner].name + " won the battle!";
  } else {
    const team = battleState.teams[battle.current_team];
    banner.className = "turn-banner team-" + battle.current_team;
    banner.textContent = team.name + "'s turn (turn " + battle.turn + ")";
  }
}

// The row of 5 small pictures under each team's active Pokémon
function rosterHtml(team) {
  let html = '<div class="roster">';
  team.pokemon.forEach(function (pokemon, position) {
    let cssClass = "mini";
    if (pokemon.current_hp === 0) {
      cssClass += " fainted";
    } else if (position === team.active) {
      cssClass += " active";
    }
    html += `<div class="${cssClass}" title="${escapeHtml(pokemon.name)}: ${pokemon.current_hp}/${pokemon.max_hp} HP">
               ${pokemonImageHtml(pokemon)}
               ${hpBarHtml(pokemon.current_hp, pokemon.max_hp)}
             </div>`;
  });
  return html + "</div>";
}

function renderBattleTeams() {
  const battle = battleState.battle;
  let html = "";

  battleState.teams.forEach(function (team, index) {
    let panelClass = "team-panel team-" + index;
    if (battle.winner === null && battle.current_team === index) {
      panelClass += " current"; // glowing frame = this team's turn
    }
    if (team.eliminated) {
      panelClass += " eliminated";
    }

    let body = "";
    if (team.eliminated) {
      body = '<p class="out-text">All Pokémon defeated</p>';
    } else {
      const pokemon = team.pokemon[team.active];
      const hitClass = battle.last_hit === index ? "hit" : ""; // shake if just attacked
      const shield = team.defending ? '<div class="shield-badge">Defending</div>' : "";
      body = `
        <div class="card active-card ${hitClass}">
          ${pokemonImageHtml(pokemon)}
          <h3>${escapeHtml(pokemon.name)}</h3>
          <div>${typeBadgesHtml(pokemon.types)}</div>
          ${hpBarWithTextHtml(pokemon.current_hp, pokemon.max_hp)}
          <div class="stats">
            <span>Atk ${pokemon.attack}</span>
            <span>Def ${pokemon.defense}</span>
            <span>Spd ${pokemon.speed}</span>
          </div>
          ${shield}
        </div>`;
    }

    html += `
      <section class="${panelClass}">
        <h2>${escapeHtml(team.name)}</h2>
        <div class="small">${team.alive_count} of ${battleState.max_team_size} Pokémon left</div>
        ${body}
        ${rosterHtml(team)}
      </section>`;
  });

  document.getElementById("battle-grid").innerHTML = html;
}

// The Attack / Defend / Switch buttons for the team whose turn it is
function renderActions() {
  const battle = battleState.battle;
  const box = document.getElementById("actions");

  if (battle.winner !== null) {
    box.innerHTML = "<h2>Battle finished</h2><p>Press New game to play again.</p>";
    return;
  }

  const myIndex = battle.current_team;
  const myTeam = battleState.teams[myIndex];
  let html = `<h2>${escapeHtml(myTeam.name)}, choose an action</h2>`;

  // Attack: one button for each opponent that is still in the game
  html += '<div class="action-group"><h3>Attack</h3>';
  battleState.teams.forEach(function (team, index) {
    if (index !== myIndex && !team.eliminated) {
      html += `<button class="btn attack-${index}" data-action="attack" data-target="${index}">
                 Attack ${escapeHtml(team.name)}</button>`;
    }
  });
  html += "</div>";

  // Defend
  html += `<div class="action-group"><h3>Defend</h3>
             <button class="btn" data-action="defend">Defend (halves the next hit)</button></div>`;

  // Switch: every other Pokémon of my team. Defeated ones are disabled.
  html += '<div class="action-group"><h3>Switch Pokémon</h3>';
  myTeam.pokemon.forEach(function (pokemon, position) {
    if (position === myTeam.active) {
      return; // this one is already fighting
    }
    if (pokemon.current_hp === 0) {
      html += `<button class="btn" disabled>${escapeHtml(pokemon.name)} (defeated)</button>`;
    } else {
      html += `<button class="btn" data-action="switch" data-pokemon="${position}">
                 ${escapeHtml(pokemon.name)} (${pokemon.current_hp} HP)</button>`;
    }
  });
  html += "</div>";

  box.innerHTML = html;
}

function renderLog() {
  const log = document.getElementById("log");
  let html = "";
  for (const line of battleState.battle.log) {
    html += `<p>${escapeHtml(line)}</p>`;
  }
  log.innerHTML = html;
  log.scrollTop = log.scrollHeight; // always show the newest line
}

function renderWinner() {
  const winner = battleState.battle.winner;
  if (winner !== null) {
    document.getElementById("winner-title").textContent = battleState.teams[winner].name + " wins!";
    document.getElementById("winner-overlay").classList.remove("hidden");
  }
}

// An Attack / Defend / Switch button was clicked
async function handleActionClick(event) {
  const button = event.target.closest("button[data-action]");
  if (!button || button.disabled) {
    return;
  }

  // Build what we send to the server
  const body = { action: button.dataset.action };
  if (body.action === "attack") {
    body.target = Number(button.dataset.target);
  }
  if (body.action === "switch") {
    body.pokemon_index = Number(button.dataset.pokemon);
  }

  // Disable all buttons while waiting, so a double click cannot play twice
  const allButtons = document.querySelectorAll("#actions button");
  allButtons.forEach(function (b) { b.disabled = true; });

  const result = await sendRequest("/api/battle/action", "POST", body);

  if (result.state) {
    battleState = result.state;
    renderBattle();
  } else {
    renderActions(); // the server did not answer: give the buttons back
  }
  // Only show a message when something was not allowed
  showMessage(result.ok ? "" : result.message, "error");
}


// ===========================================================
// Start the right page
// ===========================================================

const currentPage = document.body.dataset.page;
if (currentPage === "teams") {
  startTeamsPage();
} else if (currentPage === "battle") {
  startBattlePage();
}
