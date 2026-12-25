// The dot plots and the tables they sit in. D3 is loaded globally in index.html.
/* global d3 */

const LIMITS = [1 / 3, 3];
const TICKS = [0.5, 1, 2];

// A log scale, so "half as often" and "twice as often" are equally far from average.
// Positions are percentages, so the charts resize without being redrawn.
const x = d3.scaleLog().domain(LIMITS).range([0, 100]).clamp(true);
const at = (value) => `${x(Math.max(value, LIMITS[0]))}%`;

const whole = d3.format(",");
const twoPlaces = d3.format(".2f");
/** An interval ending at 0.998 must not read as 1.00, because which side of 1 it is on matters. */
const intervalEnd = (n) => (twoPlaces(n) === "1.00" ? n.toFixed(3) : twoPlaces(n));

const PANELS = [
  { key: "how", title: "How he gets out", first: "Kind", rate: "Share", share: true },
  { key: "when", title: "When he gets out", first: "Phase (overs)", rate: "Per 100 balls",
    labels: { powerplay: "Powerplay (1–6)", middle: "Middle (7–15)", death: "Death (16–20)" } },
  { key: "who", title: "Who gets him out", first: "Bowler type", rate: "Per 100 balls" },
  { key: "far", title: "How far in he gets out", first: "Balls faced", rate: "Per 100 balls",
    labels: { "1-10": "Balls 1–10", "11-20": "Balls 11–20", "21-30": "Balls 21–30", "31+": "Ball 31 onwards" } },
];

const SAMPLE_NOTES = {
  how: (r) => `${whole(r.outs)} dismissals.`,
  when: (r) => `${whole(r.outs)} dismissals in ${whole(r.balls)} balls. Shortened innings are left out.`,
  who: (r) => `${whole(r.outs)} dismissals credited to bowlers in ${whole(r.balls)} balls, compared with the same bowler types in the same phases. Run outs and shortened innings are left out.`,
  far: (r) => `${whole(r.outs)} dismissals in ${whole(r.balls)} balls. Every ball he faced counts, including in not-out innings.`,
};

/** Pick the index and interval for the chosen comparison. */
function view(row, compare) {
  if (compare === "pattern") {
    return { index: row.index, low: row.low, high: row.high, standsOut: row.unusual };
  }
  const { league_index: index, league_low: low, league_high: high } = row;
  const mixedBag = row.category === "other" || row.category === "unknown";
  return { index, low, high, standsOut: !mixedBag && (low > 1 || high < 1) };
}

function tagText(row, v, compare) {
  const tags = [];
  if (v.standsOut) {
    const direction = v.index > 1 ? "more" : "less";
    tags.push(compare === "pattern" ? `Unusual: ${direction} often` : `${direction === "more" ? "Above" : "Below"} average`);
  }
  if (row.small_sample) tags.push("small sample");
  return tags.join(", ");
}

const labelOf = (panel, row) => {
  const label = panel.labels?.[row.category] ?? row.category;
  return label === "lbw" ? "LBW" : label[0].toUpperCase() + label.slice(1);
};

/** One line naming the rows that stand out, e.g. "More often than usual: Bowled." */
function verdict(panel, rows, compare) {
  const usual = compare === "pattern";
  const names = (test) => rows.filter((row) => {
    const v = view(row, compare);
    return v.standsOut && test(v.index);
  }).map((row) => labelOf(panel, row)).join(", ");
  const more = names((index) => index > 1);
  const less = names((index) => index < 1);
  const than = usual ? "than usual" : "than the league average";
  const parts = [more && `More often ${than}: ${more}.`, less && `Less often ${than}: ${less}.`].filter(Boolean);
  if (parts.length > 0) return parts.join(" ");
  return usual ? "Nothing unusual here." : "Nothing clearly different from the league average.";
}

function drawAxis(cell, compare) {
  const svg = cell.append("svg").attr("class", "axis").attr("aria-hidden", "true");
  svg.append("text").attr("class", "average-label")
    .attr("x", at(1)).attr("y", 11).attr("text-anchor", "middle")
    .text(compare === "pattern" ? "Usual pattern" : "League average");
  svg.append("text").attr("x", 0).attr("y", 11).text("← less often");
  svg.append("text").attr("x", "100%").attr("y", 11).attr("text-anchor", "end").text("more often →");
  svg.selectAll(".tick").data(TICKS).join("text").attr("class", "tick")
    .attr("x", at).attr("y", 28)
    .attr("text-anchor", "middle")
    .text((t) => `${t}×`);
}

function drawRow(cell, v) {
  const svg = cell.append("svg").attr("class", "row-plot").attr("aria-hidden", "true");
  svg.selectAll(".grid").data(TICKS.filter((t) => t !== 1)).join("line")
    .attr("class", "grid").attr("x1", at).attr("x2", at).attr("y1", 0).attr("y2", "100%");
  svg.append("line").attr("class", "average")
    .attr("x1", at(1)).attr("x2", at(1)).attr("y1", 0).attr("y2", "100%");

  const marks = svg.append("g").attr("class", "marks");
  marks.append("line").attr("class", "interval")
    .attr("x1", at(v.low)).attr("x2", at(v.high)).attr("y1", "50%").attr("y2", "50%");
  // An arrowhead shows that an interval carries on past the edge of the chart.
  if (v.low < LIMITS[0]) symbolAt(marks, 0, "arrow", "M-6 0L2 -5V5Z");
  if (v.high > LIMITS[1]) symbolAt(marks, "100%", "arrow", "M6 0L-2 -5V5Z");
  // Shape as well as colour marks a finding: diamond if it stands out, circle if not.
  symbolAt(marks, at(v.index), "dot", v.standsOut
    ? "M0 -9L9 0L0 9L-9 0Z"
    : "M-6 0A6 6 0 1 0 6 0A6 6 0 1 0 -6 0Z");
}

/** Paths cannot use percentages, so each sits in a small nested SVG that can. */
function symbolAt(parent, position, className, path) {
  parent.append("svg").attr("x", position).attr("y", "50%").attr("overflow", "visible")
    .append("path").attr("class", className).attr("d", path);
}

function drawTable(section, panel, rows, compare) {
  const table = section.append("table").attr("class", "figures").attr("role", "table");
  table.append("caption").attr("class", "visually-hidden")
    .text(`${panel.title}, compared with ${compare === "pattern" ? "the usual pattern" : "the league average"}`);

  const usual = compare === "pattern";
  const columns = [panel.first, "Out", ...(usual ? ["Typical"] : []), ...(panel.share ? [] : ["Balls"]), panel.rate, "League"];
  const head = table.append("thead").attr("role", "rowgroup").append("tr").attr("role", "row");
  const header = (text) => head.append("th").attr("scope", "col").attr("role", "columnheader").text(text);
  columns.forEach(header);
  const plotHeader = header("").classed("plot", true);
  plotHeader.append("span").attr("class", "visually-hidden").text("Chart");
  drawAxis(plotHeader, compare);
  header("Index (95% interval)");

  const body = table.append("tbody").attr("role", "rowgroup");
  for (const row of rows) {
    const v = view(row, compare);
    const tr = body.append("tr").attr("role", "row")
      .classed("stands-out", v.standsOut).classed("small-sample", row.small_sample);

    const name = tr.append("th").attr("scope", "row").attr("role", "rowheader");
    name.append("span").text(labelOf(panel, row));
    const tag = tagText(row, v, compare);
    if (tag) name.append("span").attr("class", "tag").text(tag);

    const number = (heading, text) => tr.append("td").attr("class", "number").attr("role", "cell")
      .attr("data-label", heading).text(text);
    const rate = (outs) => (panel.share
      ? `${(100 * outs / row.exposure).toFixed(1)}%`
      : twoPlaces(100 * outs / row.exposure));
    number("Out", whole(row.outs));
    if (usual) number("Typical", (row.panel_outs * row.expected_share).toFixed(1));
    if (!panel.share) number("Balls", whole(row.exposure));
    number(panel.rate, rate(row.outs));
    number("League", rate(row.league_expected));

    drawRow(tr.append("td").attr("class", "plot").attr("role", "cell"), v);
    const index = tr.append("td").attr("role", "cell");
    index.append("strong").text(twoPlaces(v.index));
    index.append("span").attr("class", "range").text(` (${intervalEnd(v.low)}–${intervalEnd(v.high)})`);
  }
}

function drawBowlers(section, bowlers) {
  section.append("h3").text("Bowlers who have dismissed him most");
  section.append("p").attr("class", "quiet")
    .text("Plain counts from all his innings. The samples are far too small to call anyone his nemesis.");
  const table = section.append("table").attr("class", "bowlers");
  const head = table.append("thead").append("tr");
  const columns = [["Bowler", "bowler"], ["Type", "type"], ["Out", "outs"], ["Balls", "balls"], ["Runs", "runs"]];
  for (const [heading, key] of columns) {
    head.append("th").attr("scope", "col").classed("optional", key === "type").text(heading);
  }
  for (const bowler of bowlers) {
    const tr = table.append("tbody").append("tr");
    for (const [, key] of columns) {
      const cell = tr.append(key === "bowler" ? "th" : "td").classed("optional", key === "type").text(bowler[key]);
      if (key === "bowler") cell.attr("scope", "row");
    }
  }
}

export function drawPanels(container, batter, compare) {
  const root = d3.select(container);
  root.selectAll("*").remove();
  for (const panel of PANELS) {
    const rows = batter.panels[panel.key];
    const section = root.append("section").attr("class", "panel").attr("aria-labelledby", `title-${panel.key}`);
    section.append("h2").attr("id", `title-${panel.key}`).text(panel.title);
    section.append("p").attr("class", "verdict").text(verdict(panel, rows, compare));
    section.append("p").attr("class", "quiet").text(SAMPLE_NOTES[panel.key]({
      outs: d3.sum(rows, (r) => r.outs), balls: d3.sum(rows, (r) => r.exposure),
    }));
    drawTable(section, panel, rows, compare);
    if (panel.key === "who") drawBowlers(section, batter.bowlers);
  }
}
