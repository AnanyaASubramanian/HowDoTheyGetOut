// Loads the data, decides what to show from the URL, and fills in the page.
import { drawPanels } from "./charts.js";
import { setUpSearch } from "./search.js";

const $ = (id) => document.getElementById(id);
const SITE = "How Do You Get Him Out?";
const COMPARE = {
  pattern: {
    note: "1× is the typical number of dismissals if he got out in the same pattern as other regular batters facing the same balls. His overall quality cancels out.",
    key: "Diamond: unusual, the interval leaves out 1×",
  },
  league: {
    note: "1× is the average of every other batter in the league, including tailenders, so good batters tend to sit below it.",
    key: "Diamond: clearly above or below the league average",
  },
};

let players = [];
let current = null;    // the batter on screen

const getJSON = async (path) => {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
};
const compareChoice = () => document.querySelector("input[name=compare]:checked").value;

/** Shareable address, e.g. ?batter=virat-kohli-ba607b88. Only the ID at the end matters. */
function addressOf(player) {
  const slug = player.full_name.normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, "-");
  return `?batter=${slug}-${player.id}`;
}

function show(section, title) {
  for (const id of ["landing", "message", "batter"]) $(id).hidden = id !== section;
  document.title = title ? `${title} | ${SITE}` : SITE;
}

function showMessage(title, text) {
  $("message-title").textContent = title;
  $("message-text").textContent = text;
  show("message", title);
}

function drawComparison() {
  const compare = compareChoice();
  $("compare-note").textContent = COMPARE[compare].note;
  $("key-stands-out").textContent = COMPARE[compare].key;
  drawPanels($("panels"), current, compare);
}

function showBatter(batter) {
  current = batter;
  const number = (n) => n.toLocaleString("en");
  $("batter-name").textContent = batter.full_name;
  $("headline").textContent = batter.headline;
  $("league-summary").textContent = batter.league_summary;
  const retired = batter.retired_out
    ? ` He also retired out ${batter.retired_out === 1 ? "once" : `${batter.retired_out} times`}, which is not counted as a dismissal here.` : "";
  $("career").textContent = `IPL ${batter.first_season}–${batter.last_season}: ${number(batter.innings)} innings, `
    + `${number(batter.runs)} runs, ${number(batter.balls)} balls, ${number(batter.dismissals)} dismissals.${retired}`;
  drawComparison();
  show("batter", batter.full_name);
}

/** Show whatever the address bar asks for. */
async function route({ moveFocus = false } = {}) {
  const address = location.search;
  const wanted = new URLSearchParams(address).get("batter");
  if (!wanted) { show("landing"); return; }

  const player = players.find((p) => p.id === wanted.split("-").pop());
  if (!player) {
    showMessage("Batter not found", "That link does not match anyone in the data. Try the search box.");
  } else if (!player.has_page) {
    showMessage(player.full_name, `Not enough data. He has ${player.dismissals} IPL `
      + `dismissal${player.dismissals === 1 ? "" : "s"}, and a page needs at least 30.`);
  } else {
    try {
      const batter = await getJSON(`data/batters/${player.id}.json`);
      if (location.search !== address) return;   // someone else was chosen while this loaded
      showBatter(batter);
    } catch (error) {
      console.error(error);
      showMessage("Could not load this batter", "Check your connection and try again.");
    }
  }
  if (moveFocus) {
    window.scrollTo(0, 0);
    $($("batter").hidden ? "message-title" : "batter-name").focus({ preventScroll: true });
  }
}

function goTo(player) {
  history.pushState(null, "", addressOf(player));
  route({ moveFocus: true });
}

function fillLandingAndMethod(meta) {
  $("findings").replaceChildren(...meta.findings.map((finding) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = addressOf(finding);
    const name = document.createElement("strong");
    name.textContent = finding.full_name;
    const text = document.createElement("span");
    text.textContent = finding.headline.replace(/^He is ./, (start) => start.at(-1).toUpperCase());
    link.append(name, text);
    item.append(link);
    return item;
  }));
  $("landing-note").textContent = `These are the ${meta.findings.length} of ${meta.batters} regular batters with a `
    + "supported weakness. For the rest, search for a batter to see how he compares.";
  $("flukes").textContent = `Across all batters the site makes ${meta.comparisons.toLocaleString("en")} comparisons and `
    + `${meta.unusual} come out as unusual. With that many, some will be flukes: a simulation where nobody is truly different `
    + `still flags about ${Math.round(meta.expected_flukes)}.`;
  $("coverage").textContent = `Styles are known for ${meta.style_coverage}% of balls.`;
  const date = (d) => new Date(`${d}T00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  $("data-range").textContent = `It covers ${meta.matches.toLocaleString("en")} IPL matches from ${date(meta.first_match)} to ${date(meta.last_match)}.`;
}

async function start() {
  try {
    const [playerList, meta] = await Promise.all([getJSON("data/players.json"), getJSON("data/meta.json")]);
    players = playerList;
    fillLandingAndMethod(meta);
  } catch (error) {
    console.error(error);
    showMessage("Could not load the data", "Reload the page to try again.");
    return;
  }
  setUpSearch(players, goTo);
  document.querySelectorAll("input[name=compare]").forEach((radio) => radio.addEventListener("change", drawComparison));
  window.addEventListener("popstate", () => route());
  route();
}

start();
