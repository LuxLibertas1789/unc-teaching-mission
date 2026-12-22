// Initialize after the report has captured its clean, standalone HTML.
document.addEventListener("DOMContentLoaded", () => {
  const dialog = document.getElementById("evidence");
  if (!dialog.showModal) return;

  const {notes, references, functions, change_labels} = JSON.parse(document.getElementById("source-notes").textContent);
  const repo = {{source_url|tojson}};
  const article = document.querySelector("main");
  const title = dialog.querySelector("h2");
  const quote = dialog.querySelector("blockquote");
  const explanation = dialog.querySelector(".explanation");
  const sources = dialog.querySelector(".references");
  const sourcesHeading = dialog.querySelector(".evidence-body h3");
  const downloads = dialog.querySelector(".evidence-downloads");
  const files = dialog.querySelector(".files");

  function link(label, url) {
    const anchor = document.createElement("a");
    anchor.textContent = label;
    anchor.href = url;
    anchor.target = "_blank";
    anchor.rel = "noopener";
    return anchor;
  }

  // Only pass the recording ID and the cited time to the embedded player.
  function youtubeClip(source) {
    const url = new URL(source);
    const path = url.pathname.split("/");
    let id;
    if (url.hostname === "youtu.be") {
      id = path[1];
    } else if (["www.youtube.com", "youtube.com", "m.youtube.com"].includes(url.hostname)) {
      if (path[1] === "watch") id = url.searchParams.get("v");
      if (["live", "shorts", "embed"].includes(path[1])) id = path[2];
    }
    if (!id || !/^[\w-]{11}$/.test(id)) return;

    const time = url.searchParams.get("t") ?? url.searchParams.get("start") ??
      new URLSearchParams(url.hash.slice(1)).get("t") ?? "0";
    const parts = time.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s?)?$/);
    if (!parts) return;
    const start = Number(parts[1] || 0) * 3600 + Number(parts[2] || 0) * 60 + Number(parts[3] || 0);
    const player = new URL("https://www.youtube-nocookie.com/embed/" + id);
    if (start) player.searchParams.set("start", start);
    player.searchParams.set("playsinline", "1");
    player.searchParams.set("enablejsapi", "1");
    player.searchParams.set("origin", location.origin);
    return {src: player.href, start};
  }

  // The iframe can play independently if a browser blocks the optional error listener.
  let api;
  const players = new Set();
  function youtubeAPI() {
    if (!api) {
      api = new Promise(resolve => {
        window.onYouTubeIframeAPIReady = () => resolve(window.YT);
        const script = document.createElement("script");
        script.src = "https://www.youtube.com/iframe_api";
        script.onerror = () => resolve(null);
        document.head.append(script);
      });
    }
    return api;
  }

  function watchLink(ref, start) {
    const pad = n => String(n).padStart(2, "0");
    const hours = Math.floor(start / 3600);
    const minutes = Math.floor(start / 60) % 60;
    const time = (hours ? hours + ":" + pad(minutes) : minutes) + ":" + pad(start % 60);
    const watch = link("Watch on YouTube" + (start ? " at " + time : "") + " ↗", ref.url);
    watch.className = "button watch-clip";
    return watch;
  }

  function addClip(item, ref) {
    const clip = youtubeClip(ref.url);
    if (!clip) return;
    // A downloaded file cannot supply the site referrer YouTube requires.
    if (location.protocol === "file:") {
      item.append(watchLink(ref, clip.start));
      return;
    }
    const frame = document.createElement("iframe");
    frame.title = ref.title;
    frame.referrerPolicy = "strict-origin-when-cross-origin";
    frame.allow = "encrypted-media; picture-in-picture";
    frame.allowFullscreen = true;
    frame.loading = "lazy";
    frame.src = clip.src;
    item.append(frame);
    youtubeAPI().then(yt => {
      if (!yt || !dialog.open || !frame.isConnected) return;
      const player = new yt.Player(frame, {
        host: "https://www.youtube-nocookie.com",
        events: {
          onError(event) {
            if (!frame.isConnected) return;
            const message = document.createElement("p");
            message.textContent = [101, 150].includes(event.data)
              ? "The owner allows playback only on YouTube."
              : "This recording could not play here.";
            const watch = watchLink(ref, clip.start);
            const focused = document.activeElement === frame;
            frame.before(message, watch);
            players.delete(event.target);
            event.target.destroy();
            if (focused) watch.focus();
          }
        }
      });
      players.add(player);
    });
  }

  function clearSources() {
    for (const player of players) player.destroy();
    players.clear();
    sources.replaceChildren();
  }

  function addDownload(name, label) {
    const file = name + ".csv";
    const anchor = document.createElement("a");
    anchor.href = article.querySelector('a[download="' + file + '"]').href;
    anchor.download = file;
    anchor.textContent = label + " ↓";
    downloads.append(anchor);
  }

  function point(key) {
    const [field, year] = key.split(":");
    const shared = {
      implied_class_gap: "implied_class_size",
      class_basis_rate: year < 1991 ? "pct_graduates_of_grade9" : year < 2006 ? "afgr" : "rate",
      pct_modeled_grads_1997: "modeled_grads_1997",
      pct_modeled_grads_2017: "modeled_grads_2017",
      pct_modeled_gpa_act_2017: "modeled_gpa_act_2017",
      pct_modeled_grads_2026: "modeled_grads_2026"
    };
    return notes[key] || notes[shared[field] + ":" + year];
  }

  function show(note, trigger) {
    title.textContent = note.title;
    sourcesHeading.textContent = note === notes.standards
      ? "Selected changes and evidence" : "Original sources and preparation";
    quote.hidden = !note.quote;
    quote.textContent = note.quote ? "“" + note.quote + "”" : "";
    explanation.textContent = note.explanation;
    const detail = trigger?.getAttribute("href");
    if (detail?.startsWith("report.html#")) {
      const section = document.createElement("a");
      section.textContent = "See this section in the full report →";
      section.href = detail;
      section.className = "report-section";
      explanation.append(section);
    }
    clearSources();
    files.replaceChildren();
    downloads.replaceChildren();
    dialog.querySelector("details").open = false;

    const inputs = new Set();
    const steps = new Set(note.functions);
    for (const id of new Set(note.sources)) {
      const ref = references[id];
      const item = document.createElement("li");
      const description = document.createElement("p");
      description.textContent = ref.preparation;
      const citation = link(ref.title + "\u00a0↗", ref.url);
      if (note === notes.standards) {
        const label = document.createElement("strong");
        label.textContent = change_labels[id] || "Graduation rates";
        item.className = "policy-change";
        item.append(label, description, citation);
      } else {
        item.append(citation);
        addClip(item, ref);
        item.append(description);
      }
      sources.append(item);
      inputs.add(ref.path);
      if (ref.extractor) steps.add(ref.extractor);
    }

    const labels = {
      annual: "Annual data", population: "Population data",
      meeting: "September remarks", outlook: "Enrollment targets"
    };
    if (note.download !== "sources") addDownload(note.download, labels[note.download]);
    addDownload("sources", "Source register");

    if (note.quote && !inputs.has("data/records/duties.csv")) inputs.add("data/records/quotes.csv");
    if (note.download === "meeting") inputs.add("data/records/meeting.csv");
    for (const path of inputs) {
      const item = document.createElement("li");
      item.append(repo ? link(path, repo + path) : path);
      files.append(item);
    }
    for (const name of steps) {
      const path = functions[name];
      const item = document.createElement("li");
      const filename = path.split("/").pop().split("#")[0];
      const label = filename + " · " + name + "()";
      item.append(repo ? link(label, repo + path) : label);
      files.append(item);
    }
    dialog.showModal();
    dialog.scrollTop = 0;
  }

  // Keep publisher links intact for modified clicks and script-free readers.
  for (const anchor of article.querySelectorAll("a[data-evidence]")) {
    anchor.setAttribute("aria-haspopup", "dialog");
    anchor.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const note = notes[anchor.dataset.evidence];
      if (!note) return;
      event.preventDefault();
      show(note, anchor);
    });
  }

  // The linked heading on page 5 of the PDF opens the same timeline.
  function openStandards() {
    if (location.hash !== "#graduation-standards" || dialog.open) return;
    const trigger = article.querySelector("#graduation-standards a");
    if (!trigger) return;
    trigger.focus();
    show(notes.standards);
  }
  window.addEventListener("hashchange", openStandards);
  openStandards();

  function makeButton(element, open) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "evidence-value";
    button.setAttribute("aria-haspopup", "dialog");
    button.addEventListener("click", open);
    element.replaceWith(button);
    button.append(element);
  }

  for (const value of article.querySelectorAll("span[data-evidence]")) {
    makeButton(value, () => show(point(value.dataset.evidence)));
  }

  // The chart renderer updates the strong element in place, including linked sliders.
  for (const value of article.querySelectorAll(".reading [data-field] strong")) {
    const figure = value.closest("figure");
    const field = value.parentElement.dataset.field;
    const slider = figure.querySelector('input[type="range"]');
    makeButton(value, () => {
      if (value.textContent !== "—") {
        show(point(field + ":" + slider.value));
      } else if (field === "pct_graduates") {
        show(notes.DPI12);
      } else if (field === "rate") {
        show(notes.CFIRST);
      } else if (field === "afgr") {
        show(notes.AFMETHOD);
      }
    });
  }

  // Closing a dialog hides the player without stopping its audio. Unload it too.
  dialog.addEventListener("close", () => {
    if (!dialog.open) clearSources();
  });

  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  });
});
