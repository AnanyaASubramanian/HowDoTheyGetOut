// Search box with autocomplete, following the ARIA combobox pattern.

const MAX_SUGGESTIONS = 8;

/** Lower case, no accents or punctuation, so "de villiers" and "De Villiers" match. */
const simplify = (text) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .toLowerCase().replace(/[^a-z0-9 ]/g, "");

/** Every word typed must start a word in one of the batter's names. */
export function findPlayers(players, query) {
  const words = simplify(query).split(" ").filter(Boolean);
  if (words.length === 0) return [];
  return players.filter((player) => {
    const names = simplify(`${player.full_name} ${player.all_names}`).split(" ");
    return words.every((word) => names.some((name) => name.startsWith(word)));
  }).slice(0, MAX_SUGGESTIONS);   // already sorted by dismissals, so the best known come first
}

export function setUpSearch(players, onChoose) {
  const input = document.getElementById("search");
  const list = document.getElementById("suggestions");
  const status = document.getElementById("search-status");
  let matches = [];
  let active = -1;

  function close() {
    list.hidden = true;
    active = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  function choose(player) {
    input.value = "";
    close();
    onChoose(player);
  }

  function highlight(position) {
    active = position;
    [...list.children].forEach((item, i) => item.setAttribute("aria-selected", String(i === active)));
    input.setAttribute("aria-activedescendant", `suggestion-${active}`);
    list.children[active].scrollIntoView({ block: "nearest" });
  }

  function update() {
    matches = findPlayers(players, input.value);
    close();
    status.textContent = input.value.trim() === "" ? ""
      : matches.length === 0 ? "No batter found" : `${matches.length} suggestions`;
    if (matches.length === 0) return;
    list.replaceChildren(...matches.map((player, i) => {
      const item = document.createElement("li");
      item.id = `suggestion-${i}`;
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", "false");
      const name = document.createElement("span");
      name.textContent = player.full_name;
      const count = document.createElement("span");
      count.className = "count";
      count.textContent = player.has_page ? `${player.dismissals} dismissals` : "too little data";
      item.append(name, count);
      // mousedown fires before the input loses focus, which would close the list.
      item.addEventListener("mousedown", (event) => { event.preventDefault(); choose(player); });
      return item;
    }));
    list.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  input.addEventListener("input", update);
  input.addEventListener("focus", update);
  input.addEventListener("blur", close);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { close(); return; }
    if (matches.length === 0 || list.hidden) return;
    if (event.key === "ArrowDown") highlight((active + 1) % matches.length);
    else if (event.key === "ArrowUp") highlight((active <= 0 ? matches.length : active) - 1);
    else if (event.key === "Enter") choose(matches[Math.max(active, 0)]);
    else return;
    event.preventDefault();
  });
}
