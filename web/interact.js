"use strict";
(() => {
  const datasets = JSON.parse(document.getElementById("values").textContent);
  const data = datasets.annual;
  // A saved single-file edition carries its own charts and downloads. Cross-edition
  // links in that copy go to the public site.
  const saved = document.documentElement.cloneNode(true);
  const hosted = /^https?:$/.test(location.protocol);
  const published = document.querySelector('link[rel="canonical"]')?.href || (hosted ? location.href : null);
  saved.querySelectorAll('.share-tools a[href$=".html"]:not([download])').forEach(link=>{
    if (published) link.href = new URL(link.getAttribute("href"), published).href;
  });
  const standalone = "<!doctype html>\n" + saved.outerHTML;
  // Keep the embedded PDF in saved copies. On Pages the link is also shareable.
  if (hosted) {
    document.querySelector(".main-download").href = new URL(document.querySelector(".main-download").download, location.href).href;
  }
  document.getElementById("offline").addEventListener("click", event => {
    const url = URL.createObjectURL(new Blob([standalone], {type:"text/html;charset=utf-8"}));
    event.currentTarget.href = url;
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  });
  const copy = document.getElementById("copy-link");
  if (/^https?:$/.test(location.protocol) && navigator.clipboard) {
    copy.hidden = false;
    copy.addEventListener("click",async () => {
      const status = document.getElementById("share-status");
      try {
        await navigator.clipboard.writeText(location.href);
        status.textContent = "Link copied";
      } catch {
        status.textContent = "Select the address bar to copy this link.";
      }
    });
  }
  const format = (value, unit) => {
    if (value == null) return "—";
    if (unit === "index") return value.toFixed(1);
    if (unit === "per100") return value.toFixed(2);
    if (unit === "percent" || unit === "rate") return value.toFixed(unit === "rate" ? 1 : 2) + "%";
    return (unit === "dollars" ? "$" : "") + value.toLocaleString("en-US");
  };
  if (document.getElementById("history-year")) {
    // The bars and average use the same annual pairs of class sizes.
    const historyYear = document.getElementById("history-year");
    const columns = document.querySelector(".history-columns");
    function showHistory(year) {
      const row = data[year];
      const rate = row.pct_grade9 == null ? "No comparison" : row.pct_grade9.toFixed(2)+" per 100";
      const counts = row.grade9 == null ?
        "The fall "+(year-4)+" ninth-grade count is missing." :
        format(row.residents)+" NC first-years at UNC compared with "+format(row.grade9)+" public ninth graders in fall "+row.grade9_fall+".";
      historyYear.value = year;
      historyYear.setAttribute("aria-valuetext",year+", "+rate+". "+counts);
      columns.querySelector(".selected")?.classList.remove("selected");
      columns.querySelector('[data-year="'+year+'"]').classList.add("selected");
      document.getElementById("history-date").textContent = year;
      document.getElementById("history-rate").textContent = rate;
      document.getElementById("history-counts").textContent = counts;
    }
    function pickHistory(event) {
      const bar = event.target.closest("[data-year]");
      if (bar && historyYear.value !== bar.dataset.year) showHistory(bar.dataset.year);
    }
    columns.addEventListener("pointermove", e => { if (e.pointerType !== "touch") pickHistory(e); });
    columns.addEventListener("click",pickHistory);
    historyYear.addEventListener("input",()=>showHistory(historyYear.value));
    historyYear.parentNode.hidden = false;
    showHistory(historyYear.value);
  }
  const figures = new Map();
  document.querySelectorAll(".graphic[data-chart]").forEach(fig => {
    const { chart, min, max, unit } = fig.dataset;
    const first = Number(min), last = Number(max);
    const slider = fig.querySelector("input[type=range]");
    const svg = fig.querySelector("svg");
    const guide = svg.querySelector(".guide");
    const toggles = Array.from(fig.querySelectorAll("[data-toggle]"));
    const render = (year, sync = true) => {
      if (year < first || year > last) return;
      const row = datasets[fig.dataset.set][year];
      slider.value = String(year);
      const dated = chart === "fixed" || chart === "share";
      fig.querySelector(".yr").textContent = dated ? "Fall "+year : year;
      fig.querySelectorAll("[data-pick-year]").forEach(button => {
        button.setAttribute("aria-pressed", String(Number(button.dataset.pickYear) === year));
      });
      const x = 60 + 520 * (year - first) / (last - first);
      for (const attr of ["x1", "x2"]) guide.setAttribute(attr, x);
      svg.querySelectorAll(".active").forEach(node => node.classList.remove("active"));
      svg.querySelectorAll('[data-year="' + year + '"]').forEach(node => node.classList.add("active"));
      const verbal = [year];
      fig.querySelectorAll("[data-field]").forEach(span => {
        const key = span.dataset.field;
        const value = key === "implied_class_size" || key === "implied_class_gap" ? Math.round(row[key]) : row[key];
        const str = format(value, span.dataset.unit || unit);
        if (key === "class_basis_rate") span.querySelector("small").textContent = row.class_basis_method;
        span.querySelector("strong").textContent = str;
        let detail = span.querySelector(".formula");
        if (!detail) {
          detail = document.createElement("small");
          detail.className = "formula";
          span.append(detail);
        }
        if (chart === "aligned") {
          detail.textContent = format(row.residents)+" in-state first-years in "+year+" ÷ "+format(row.grade9)+" ninth graders in fall "+row.grade9_fall;
        } else if (chart === "growth-trend") {
          detail.textContent = format(row[key.replace("_growth","")]) + " students";
        } else if (chart === "official") {
          detail.textContent = row.cohort ? format(row.on_time)+" of "+format(row.cohort) : "Published rate only";
        } else if (chart === "rate") {
          if (key === "rate") {
            detail.textContent = row.rate == null ? "First reported in 2006" : "Published by NC DPI";
          } else if (key === "afgr") {
            detail.textContent = row.afgr == null ? "No table value" : "Grades 8–10 averaged";
          } else {
            detail.textContent = row.early_proxy == null ? "Through 1990 only" :
              format(row.graduates)+" ÷ "+format(row.grade9)+" (fall "+row.grade9_fall+")";
          }
        }
        else if (key === "pct_graduates" && str === "—") detail.textContent = "No annual diploma count";
        else if (key.startsWith("pct_modeled_")) {
          const amount = row[key.slice(4)];
          const baseYear = (key === "pct_modeled_grads_1997" && year === 1997) ||
            (key === "pct_modeled_gpa_act_2017" && year === 2017);
          detail.textContent = format(row.residents)+" ÷ "+format(Math.round(amount))+
            (baseYear ? " (base year)" : " modeled");
        }
        else if (str === "—") {
          detail.textContent = chart === "targets" ? "No board range" :
            key === "annual_registration" ? "2025–26 only" : "No fall count";
          if (chart !== "targets" && chart !== "headcount") detail.textContent = "No observation";
        }
        else if (chart === "pace") {
          const value = row[key.replace("_index","")];
          detail.textContent = format(value) + " · " + (row[key] > 100 ? "+" : "") + (row[key]-100).toFixed(1) + "% since 1970";
        }
        else if (chart === "targets") {
          const seats = row[key.replace("_grade9_pct","")];
          detail.textContent = format(seats) + " ÷ " + format(row.grade9);
        }
        else if (key === "annual_registration") detail.textContent = "2025–26 school year";
        else if (key.startsWith("pct_")) {
          detail.textContent = format(row.residents) + " ÷ " + format(row[key.slice(4)]);
        } else detail.textContent = "";
        if (!span.hidden) verbal.push(span.querySelector("small").textContent + " " + (str === "—" ? detail.textContent : str));
      });
      slider.setAttribute("aria-valuetext", verbal.join(", "));
      if (sync) {
        const partner = {share:"fixed",fixed:"share",diplomas:"entrants",entrants:"diplomas",classes:"rate",rate:"classes",pace:"headcount",headcount:"pace"}[chart];
        if (figures.has(partner)) figures.get(partner)(year,false);
      }
    };
    figures.set(chart, render);
    fig.querySelectorAll("[data-pick-year]").forEach(button => {
      button.addEventListener("click", () => render(Number(button.dataset.pickYear)));
    });
    slider.addEventListener("input", () => render(Number(slider.value)));
    const pick = event => {
      const pt = new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());
      const portion = Math.max(0, Math.min(1, (pt.x-60)/520));
      render(Math.round(first + portion*(last-first)));
    };
    svg.addEventListener("pointermove", event => { if (event.pointerType !== "touch") pick(event); });
    svg.addEventListener("click", pick);
    toggles.forEach(input => input.addEventListener("change", () => {
      if (!toggles.some(box => box.checked)) input.checked = true;
      const key = input.dataset.toggle;
      fig.querySelector('[data-track="' + key + '"]').style.display = input.checked ? "" : "none";
      fig.querySelector('[data-field="' + key + '"]').hidden = !input.checked;
      render(Number(slider.value),false);
    }));
    render(Number(slider.value),false);
  });
  document.querySelector("#print").addEventListener("click", () => window.print());
  if (document.body.classList.contains("benchmark")) {
    return;
  }
  // One year controls the full-height bars, the separate UNC comparison, and the counts.
  const stack = document.getElementById("class-size");
  const home = stack.parentNode;
  const dialog = document.getElementById("stack-dialog");
  const expand = stack.querySelector("#stack-expand");
  const mode = stack.querySelector("#stack-mode");
  const yearSelect = stack.querySelector("#stack-year");
  const range = stack.querySelector("input[type=range]");
  const panels = [...stack.querySelectorAll(".stack-panel")];
  const setText = (selector, value) => {stack.querySelector(selector).textContent = value;};
  let available, panel;
  function showYear(year) {
    if (!available.includes(year)) return;
    const tracked = mode.value === "cohort";
    const row = data[year];
    const total = row[mode.value];
    const diplomas = row[tracked ? "on_time" : "graduates"];
    yearSelect.value = range.value = year;
    panel.querySelectorAll(".chosen").forEach(col => col.classList.remove("chosen"));
    panel.querySelectorAll('[data-year="'+year+'"]').forEach(col => col.classList.add("chosen"));
    setText("#stack-date", tracked ? "Class of " + year : "Fall " + row.grade9_fall);
    setText("#stack-total", format(total));
    setText("#stack-base", tracked ? "DPI adjusted cohort" : "Public ninth graders");
    setText(".key-complete small", tracked ? "Graduated within four years" : "Annual public HS diplomas");
    setText(".key-gap small", tracked ? "No diploma within four years" : "Difference in counts");
    const parts = [["complete",diplomas],["gap",row[mode.value+"_gap"]],["unc",row.residents]];
    const spoken = [year];
    for (const [name,count] of parts) {
      const key = ".key-"+name;
      const percent = count == null ? "—" : format(100*count/total,"percent");
      setText(key+" b", format(count));
      setText(key+" strong",percent);
      spoken.push(stack.querySelector(key+" small").textContent+" "+percent);
    }
    range.setAttribute("aria-valuetext",spoken.join(", "));
    const summary = tracked ?
      "NC DPI reports a four-year graduation rate of "+format(row.rate,"rate")+" for "+year+". The bars use exact counts. Some students without a diploma at the deadline graduate later." :
      diplomas == null ? "The annual diploma total for "+year+" is unavailable here. Switch to the DPI adjusted cohort for four-year outcomes." :
      "The "+format(diplomas)+" HS diplomas awarded in "+year+" include students who started high school in different years. The difference in counts cannot measure dropouts.";
    setText(".stack-sum",summary);
  }
  function setup() {
    const prior = Number(yearSelect.value);
    const tracked = mode.value === "cohort";
    for (const item of panels) item.hidden = item.dataset.mode !== mode.value;
    panel = panels.find(el=>!el.hidden);
    available = [...panel.querySelectorAll(".stack-zoom .column:not(.empty)")].map(el=>Number(el.dataset.year));
    range.min = panel.dataset.first;
    range.max = panel.dataset.last;
    yearSelect.replaceChildren(...available.map(y=>new Option(y,y)));
    setText("#stack-title", tracked ? "Four-year outcomes per 100 students in the adjusted cohort" : "Annual HS diplomas per 100 earlier ninth graders");
    const note = tracked ?
      "DPI starts with first-time ninth graders and adjusts for transfers. Missing headcounts leave 2010–12 blank. Neither segment measures dropouts." :
      "The census includes repeaters. Moves and graduation timing also affect the gap. Annual HS diplomas cover 1969–2025.";
    setText("#stack-note",note+" UNC counts include private school, home school and earlier graduates. We cannot identify which students enrolled.");
    showYear(available.includes(prior) ? prior : available[available.length-1]);
  }
  function seek() {
    const value = Number(range.value);
    const direction = value < Number(yearSelect.value) ? -1 : 1;
    let pick=value;
    while (pick>=Number(range.min) && pick<=Number(range.max) && !available.includes(pick)) pick+=direction;
    showYear(pick);
  }
  function point(event) {
    const rect = event.currentTarget.getBoundingClientRect();
    const frac = (event.clientX-rect.left)/rect.width;
    const year = Number(range.min)+Math.floor(frac*(Number(range.max)-Number(range.min)+1));
    showYear(year);
  }
  for (const el of stack.querySelectorAll(".columns")) {
    el.addEventListener("pointermove",e=>{if (e.pointerType!=="touch") point(e);});
    el.addEventListener("click",point);
  }
  mode.addEventListener("change",setup);
  yearSelect.addEventListener("change",()=>showYear(Number(yearSelect.value)));
  range.addEventListener("input",seek);
  stack.querySelector(".stack-tools").hidden = stack.querySelector(".stack-slider").hidden = false;
  if (typeof dialog.showModal === "function") {
    expand.hidden = false;
    expand.addEventListener("click",()=>{
      if (dialog.open) return dialog.close();
      home.style.minHeight = home.getBoundingClientRect().height + "px";
      dialog.append(stack);
      expand.textContent = "Exit full screen";
      dialog.showModal();
      dialog.scrollTop=0;
      expand.focus({preventScroll:true});
    });
    dialog.addEventListener("close",()=>{
      home.append(stack);
      home.style.minHeight = "";
      expand.textContent = "Full screen";
      expand.focus({preventScroll:true});
    });
  }
  setup();
  const compare = document.querySelector("#calculator");
  const selectors = [...compare.querySelectorAll("select")];
  const refresh = () => {
    const [a,b] = selectors.map(el => data[el.value]);
    compare.querySelectorAll("[data-compare]").forEach(row => {
      const k = row.dataset.compare, unit = k.startsWith("pct_") ? "percent" : "count";
      const change = b[k]==null || a[k]==null ? null : b[k]-a[k];
      row.cells[1].textContent = format(a[k],unit);
      row.cells[2].textContent = format(b[k],unit);
      row.cells[3].textContent = change == null ? "—" : (change > 0 ? "+" : change < 0 ? "−" : "") +
        (unit === "percent" ? Math.abs(change).toFixed(2)+" pp" : format(Math.abs(change)));
    });
  };
  selectors.forEach(select => select.addEventListener("change",refresh));
  refresh();
})();

// The record stays readable with scripts disabled. Each paragraph has a stable link.
(() => {
  const root = document.getElementById("meeting");
  if (!root) return;
  const groups = [...root.querySelectorAll(".transcript-group")];
  const speaker = root.querySelector("#guide-speaker");
  const query = root.querySelector("#guide-query");
  const excerpts = root.querySelector("#guide-quotes");
  const toggle = root.querySelector("#guide-toggle");
  const count = root.querySelector("#guide-count");
  const normalize = s => s.toLowerCase().replace(/[,’']/g,"");
  const passages = [...root.querySelectorAll(".passage")].map(el => ({
    el, hasQuote:!!el.querySelector(".excerpt"), text:normalize(el.textContent)
  }));
  const label = () => {
    toggle.textContent = groups.every(g=>g.hidden || g.open) ? "Collapse all" : "Expand all";
  };
  const filter = () => {
    const search = normalize(query.value.trim());
    let total = 0;
    for (const {el,hasQuote,text} of passages) {
      el.hidden = !!((speaker.value && el.dataset.person !== speaker.value)
        || (excerpts.checked && !hasQuote) || !text.includes(search));
      if (!el.hidden) total++;
    }
    groups.forEach((g,i) => {
      const n = g.querySelectorAll(".passage:not([hidden])").length;
      g.querySelector("summary small").textContent = n;
      g.hidden = !n;
      g.open = !!(n && (speaker.value || search || excerpts.checked || i===0));
    });
    toggle.hidden = !total;
    count.textContent = total ? total + (total===1 ? " passage" : " passages") : "No matches. Try another speaker or phrase.";
    label();
  };
  const reset = () => {
    speaker.value = query.value = "";
    excerpts.checked = false;
    filter();
  };
  const reveal = () => {
    const target = document.getElementById(location.hash.slice(1));
    if (!target || !target.matches(".passage, .transcript-group")) return;
    if (target.hidden) reset();
    target.closest("details").open = true;
    target.scrollIntoView({block:"start"});
  };
  groups.forEach(g=>g.addEventListener("toggle",label));
  toggle.addEventListener("click",() => {
    const expand = groups.some(g=>!g.hidden && !g.open);
    groups.forEach(g=>g.open=!g.hidden && expand);
    label();
  });
  speaker.addEventListener("change",filter);
  query.addEventListener("input",filter);
  excerpts.addEventListener("change",filter);
  root.querySelector("#guide-reset").addEventListener("click",reset);
  root.querySelector("#guide-controls").hidden = toggle.hidden = false;
  window.addEventListener("hashchange",reveal);
  root.querySelectorAll('a[href^="#clip-"]').forEach(a=>a.addEventListener("click",() => {
    if (a.hash === location.hash) reveal();
  }));
  reveal();
})();
