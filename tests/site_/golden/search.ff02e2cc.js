// The one script on the site: client-side search over the prebuilt index, a
// copy button for every value or question a page offers to copy, and the tabs of
// the client picker on /connect/. Without JavaScript this file never runs and the
// site stays fully navigable; the #search container is empty until this fills
// it, or, on a site with a text search, is a form whose own field submits to it.
// No cookies, no storage, no requests except the two index fetches, relative to
// the page.
//
// Where #search is that form and carries dataset.textSearch, the script adopts
// its field rather than adding one, and every list it shows ends with a row
// leading to the text search for the query, "No results" included. That row is
// a link built from the form's own action, so following it is navigation the
// reader chose and not a request this script makes, and Enter with no row
// highlighted is left to the browser, which submits the form.
//
// The second index holds every CAS, EC and Index number an entry prints, and is
// fetched only when it can answer: for a query that opens with a digit, or from
// the first keystroke on a page whose #search carries data-substances. A number
// typed without hyphens is read here through its check digit, as CAS by placing
// the hyphens before the last digit and the two before it, and with exactly
// seven digits also as EC; every reading that passes is matched exactly. The
// readings are the same rules the pipeline identifies numbers by, and a test
// holds this copy to them over values cut from the committed fixtures.
//
// The control is the combobox with a listbox popup described by the WAI-ARIA
// Authoring Practices: the input keeps focus throughout, owns the list through
// aria-controls, says whether it is open through aria-expanded, and names the
// highlighted row through aria-activedescendant. ArrowDown, ArrowUp, Home and
// End move the highlight; Enter opens it; Escape empties the box and closes the
// list. Without a text search, Enter with nothing highlighted still opens the
// first row, which is now a row the reader has been told about: the status line
// has already announced how many results there are.
//
// Every row is a plain link, so the mouse path never depended on any of the key
// handling above and still does not: middle-click, copy address and open in a new
// tab all work because the row is an anchor before it is an option. The status
// line is the only element on the page with live semantics; it is off-screen,
// announces the count politely, and says nothing at all until a query is long
// enough to be searched. A query that finds nothing is also said on screen, as a
// row that is not an option, so the list stays closed to assistive technology
// while a sighted reader is not left looking at nothing.
"use strict";

// The hyphen forms a pasted number may carry, read as the ASCII hyphen.
var HYPHENS = /[\u2010\u2011\u2012\u2013\u2212]/g;

function casValue(text) {
  var parts = /^(\d{2,7})-(\d{2})-(\d)$/.exec(text);
  if (!parts) return null;
  var first = parts[1].replace(/^0+/, "");
  if (first.length < 2) return null;
  var digits = first + parts[2];
  var sum = 0;
  for (var at = 0; at < digits.length; at++) {
    sum += Number(digits.charAt(digits.length - 1 - at)) * (at + 1);
  }
  return sum % 10 === Number(parts[3]) ? first + "-" + parts[2] + "-" + parts[3] : null;
}

function ecValue(text) {
  var parts = /^([2-9]\d{2})-(\d{3})-(\d)$/.exec(text);
  if (!parts) return null;
  var digits = parts[1] + parts[2];
  var sum = 0;
  for (var at = 0; at < 6; at++) sum += Number(digits.charAt(at)) * (at + 1);
  var check = sum % 11 === 10 ? 1 : sum % 11;
  return check === Number(parts[3]) ? text : null;
}

function indexValue(text) {
  var parts = /^(\d{3})-(\d{3})-(\d{2})-([\dX])$/.exec(text);
  if (!parts) return null;
  var digits = parts[1] + parts[2] + parts[3];
  var sum = 0;
  for (var at = 0; at < 8; at++) sum += Number(digits.charAt(at)) * (at + 1);
  var check = sum % 11 === 10 ? "X" : String(sum % 11);
  return check === parts[4] ? digits.slice(0, 3) + "-" + digits.slice(3, 6) +
    "-" + digits.slice(6) + "-" + check : null;
}

// Every identifier a typed value can be read as, as [scheme, value] pairs.
function readIdentifier(text) {
  var value = text.replace(HYPHENS, "-").trim().replace(/\s+/g, " ");
  var found = [];
  function keep(scheme, read) { if (read !== null) found.push([scheme, read]); }
  if (value.indexOf("-") >= 0) {
    keep("cas", casValue(value));
    keep("ec", ecValue(value));
    keep("index", indexValue(value));
  } else if (/^\d{5,10}$/.test(value)) {
    var n = value.length;
    keep("cas", casValue(value.slice(0, n - 3) + "-" + value.slice(n - 3, n - 1) + "-" +
      value.charAt(n - 1)));
    if (n === 7) {
      keep("ec", ecValue(value.slice(0, 3) + "-" + value.slice(3, 6) + "-" + value.charAt(6)));
    }
  }
  return found;
}

(function () {
  var container = document.getElementById("search");
  if (!container) return;
  var root = container.dataset.root || "";
  var numbers = container.dataset.substances !== undefined;
  var textSearch = container.tagName === "FORM" && container.dataset.textSearch !== undefined;

  var adopted = container.tagName === "FORM" ? container.querySelector("input") : null;
  var input = adopted || document.createElement("input");
  input.type = "search";
  var asked = numbers ? "Find an act, provision or CAS or EC number" : "Find an act or provision";
  if (textSearch) asked += ", or search the text";
  // The box is narrow beside the header's other items, so it shows the short form; its
  // label keeps every kind of thing it finds.
  input.placeholder = "Find an act or provision…";
  input.setAttribute("aria-label", asked);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  // The list below is the only one: the browser's saved entries for `q` would open over it.
  input.setAttribute("autocomplete", "off");
  input.setAttribute("aria-haspopup", "listbox");
  input.setAttribute("aria-controls", "search-results");
  input.setAttribute("aria-expanded", "false");
  var results = document.createElement("ul");
  results.className = "results";
  results.id = "search-results";
  results.setAttribute("role", "listbox");
  results.setAttribute("aria-label", "Search results");
  results.hidden = true;
  var status = document.createElement("div");
  status.className = "visually-hidden";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  status.setAttribute("aria-atomic", "true");
  if (!adopted) container.appendChild(input);
  container.appendChild(results);
  container.appendChild(status);

  // The rendered rows, in the order they are shown, and which of them is highlighted.
  var options = [];
  var active = -1;

  // Each index is fetched once, the first time it is asked for, and kept.
  var loaded = {};
  function fetched(name) {
    if (!loaded[name]) {
      loaded[name] = fetch(root + name)
        .then(function (response) { return response.json(); })
        .then(function (payload) { return payload.entries; })
        // A file that fails to load is asked for again next time, and searches without it.
        .catch(function () { delete loaded[name]; return []; });
    }
    return loaded[name];
  }
  function load(digits) {
    var second = digits || numbers ? fetched("substance-index.json") : Promise.resolve([]);
    return Promise.all([fetched("search-index.json"), second]);
  }

  // A label match scores below 3 and a title match from 4 up, so every row found
  // by its name ranks above every row found only by its provision's title.
  function score(entry, query) {
    var label = entry.label.toLowerCase();
    if (label === query) return 0;
    if (label.startsWith(query)) return 1;
    var at = label.indexOf(query);
    if (at >= 0) return 2 + at / label.length;
    var title = (entry.title || "").toLowerCase();
    at = title.indexOf(query);
    return at < 0 ? -1 : 4 + at / title.length;
  }

  // A number matches exactly, by any reading of it, or by its leading digits from
  // four on and never in the middle; a name matches the title from three letters.
  function numberScore(entry, query, readings) {
    var label = entry.label.toLowerCase();
    if (label === query || readings.indexOf(label) >= 0) return 0;
    if (/^\d/.test(query)) return query.length >= 4 && label.startsWith(query) ? 1 : -1;
    if (query.length < 3) return -1;
    var title = (entry.title || "").toLowerCase();
    var at = title.indexOf(query);
    return at < 0 ? -1 : 4 + at / title.length;
  }

  // What each kind of entry in the index is called on screen. An alias leads to
  // an act, so it is called one. An identifier is an act's or an amending act's,
  // and which one is read off where it leads.
  var KIND = {
    act: "Act",
    alias: "Act",
    celex: "Act",
    provision: "Provision",
    amending: "Amending act",
    substance: "Substance"
  };

  function kindWord(entry) {
    if (entry.kind === "celex" && entry.url.indexOf("amendments/") === 0) return KIND.amending;
    return KIND[entry.kind] || entry.kind;
  }

  function counted(total) {
    if (total === 0) return "No results";
    return total === 1 ? "1 result" : total + " results";
  }

  // The last row of every list on a site with a text search: the same query, sent
  // where the form would send it.
  function textOption(typed, at) {
    var item = document.createElement("li");
    item.id = "search-option-" + at;
    item.setAttribute("role", "option");
    item.setAttribute("aria-selected", "false");
    var link = document.createElement("a");
    link.href = container.getAttribute("action") + "?" + new URLSearchParams({ q: typed });
    link.textContent = "Search the text for \u201c" + typed + "\u201d";
    item.appendChild(link);
    return item;
  }

  // `searched` is false where no query was run at all, which is a different thing
  // from a query that found nothing and must not be announced as one. `typed` is
  // the query as typed, for the text search row.
  function render(matches, searched, typed) {
    results.textContent = "";
    options = [];
    active = -1;
    input.removeAttribute("aria-activedescendant");
    matches.forEach(function (entry, at) {
      var item = document.createElement("li");
      item.id = "search-option-" + at;
      item.setAttribute("role", "option");
      item.setAttribute("aria-selected", "false");
      var link = document.createElement("a");
      link.href = root + entry.url;
      link.textContent = entry.label + " ";
      if (entry.title) {
        // The law's own words, so text and never markup. A title with no lower-case
        // letter is set in small capitals, the rule the pages use.
        var title = document.createElement("span");
        title.className = entry.title === entry.title.toUpperCase() ? "ttl ttl--caps" : "ttl";
        title.textContent = entry.title;
        link.appendChild(title);
        link.appendChild(document.createTextNode(" "));
      }
      var kind = document.createElement("span");
      kind.className = "kind";
      kind.textContent = kindWord(entry);
      link.appendChild(kind);
      item.appendChild(link);
      results.appendChild(item);
      options.push(item);
    });
    if (searched && matches.length === 0) {
      var empty = document.createElement("li");
      empty.className = "empty";
      empty.setAttribute("role", "presentation");
      empty.textContent = counted(0);
      results.appendChild(empty);
    }
    if (searched && textSearch) {
      var text = textOption(typed, matches.length);
      results.appendChild(text);
      options.push(text);
    }
    results.hidden = !searched && matches.length === 0;
    input.setAttribute("aria-expanded", options.length === 0 ? "false" : "true");
    status.textContent = searched ? counted(matches.length) : "";
  }

  function highlight(next) {
    if (options.length === 0) return;
    if (active >= 0) {
      options[active].classList.remove("active");
      options[active].setAttribute("aria-selected", "false");
    }
    active = next;
    var option = options[active];
    option.classList.add("active");
    option.setAttribute("aria-selected", "true");
    input.setAttribute("aria-activedescendant", option.id);
    // The list scrolls at 60vh, so a highlight can otherwise move out of sight.
    option.scrollIntoView({ block: "nearest" });
  }

  function follow(option) {
    var link = option.querySelector("a");
    if (link) window.location.href = link.href;
  }

  // Only the newest query renders: an older one still waiting on the second
  // file must not overwrite the answer to a query typed after it.
  var asking = 0;
  function search(query) {
    var q = query.trim().toLowerCase().replace(/\s+/g, " ");
    var mine = ++asking;
    if (q.length < 2) { render([], false); return; }
    var digits = /^\d/.test(q);
    load(digits).then(function (both) {
      if (mine !== asking) return;
      var readings = readIdentifier(q.toUpperCase()).map(function (pair) {
        return pair[1].toLowerCase();
      });
      var scored = [];
      both[0].forEach(function (entry) {
        var s = score(entry, q);
        if (s >= 0) scored.push([s, entry]);
      });
      both[1].forEach(function (entry) {
        var s = numberScore(entry, q, readings);
        if (s >= 0) scored.push([s, entry]);
      });
      scored.sort(function (a, b) {
        return a[0] - b[0] || a[1].label.localeCompare(b[1].label);
      });
      var shown = scored.slice(0, 12).map(function (pair) { return pair[1]; });
      render(shown, true, query.trim());
    });
  }

  input.addEventListener("input", function () { search(input.value); });
  input.addEventListener("keydown", function (event) {
    var count = options.length;
    if (event.key === "Escape") { input.value = ""; asking++; render([], false); return; }
    if (count === 0) return;
    // preventDefault throughout: the caret would otherwise jump to an end of the
    // query on every arrow key, and Enter would submit whatever encloses the box.
    if (event.key === "Enter") {
      if (textSearch && active < 0) return;
      event.preventDefault();
      follow(options[active < 0 ? 0 : active]);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      highlight((active + 1) % count);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      highlight((active <= 0 ? count : active) - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      highlight(0);
    } else if (event.key === "End") {
      event.preventDefault();
      highlight(count - 1);
    }
  });
  document.addEventListener("click", function (event) {
    if (!container.contains(event.target)) render([], false);
  });
})();

// Copy buttons. Every element carrying data-copy offers its value: the
// attribute's own when it has one, else the element's text, which is what the
// page shows, so what is copied is what was read. A question chip (q.ask-q)
// becomes the button itself; any other value gets a "Copy" button beside it, in
// the room the sheet reserved, so nothing moves. The clipboard API is tried
// first and the selection with execCommand second; when both fail the text is
// left selected and the reader is told the keys to press. One polite live
// region, made once, says what happened.
(function () {
  if (!document.querySelectorAll) return;
  var targets = document.querySelectorAll("[data-copy]");
  if (targets.length === 0) return;
  var keys = /Mac/.test(navigator.platform || "") ? "Press ⌘C" : "Press Ctrl+C";
  var live = document.querySelector(".copied");
  if (!live) {
    live = document.createElement("p");
    live.className = "copied visually-hidden";
    live.setAttribute("aria-live", "polite");
    document.body.appendChild(live);
  }

  function say(words) {
    live.textContent = "";
    window.setTimeout(function () { live.textContent = words; }, 50);
  }

  function selectAll(node) {
    var range = document.createRange();
    range.selectNodeContents(node);
    var selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
  }

  function legacy(node) {
    selectAll(node);
    var copied = false;
    try { copied = document.execCommand("copy"); } catch (error) { copied = false; }
    if (copied) window.getSelection().removeAllRanges();
    return copied;
  }

  function write(text, node, done) {
    if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(
        function () { done(true); },
        function () { done(legacy(node)); }
      );
    } else {
      done(legacy(node));
    }
  }

  // The glyph is drawn by the sheet, a copy mark that .is-copied turns into a
  // check; with the label, the state never rests on colour alone.
  function glyph() {
    var mark = document.createElement("span");
    mark.className = "cx-copy";
    mark.setAttribute("aria-hidden", "true");
    return mark;
  }

  function show(button, label, copied) {
    var words = button.querySelector(".copy-label");
    if (words) words.textContent = label;
    button.classList.toggle("is-copied", copied);
  }

  function failed(button, node, hint) {
    selectAll(node);
    say(keys + " to copy");
    if (hint) {
      hint.textContent = keys + " to copy";
      hint.hidden = false;
    } else {
      show(button, keys, false);
    }
    window.setTimeout(function () {
      if (hint) hint.hidden = true; else show(button, "Copy", false);
    }, 4000);
  }

  function offer(button, node, text, hint, idle) {
    var timer = 0;
    button.addEventListener("click", function () {
      write(text, node, function (copied) {
        if (!copied) { failed(button, node, hint); return; }
        show(button, "Copied", true);
        say("Copied");
        window.clearTimeout(timer);
        timer = window.setTimeout(function () { show(button, idle, false); }, 2000);
      });
    });
  }

  [].forEach.call(targets, function (node) {
    var text = node.getAttribute("data-copy") || node.textContent;
    var button = document.createElement("button");
    button.type = "button";
    if (node.tagName === "Q" && node.classList.contains("ask-q")) {
      button.className = "ask-q";
      button.setAttribute("aria-label", "Copy: " + text);
      node.parentNode.replaceChild(button, node);
      node.removeAttribute("class");
      node.removeAttribute("data-copy");
      button.appendChild(node);
      button.appendChild(glyph());
      var hint = document.createElement("span");
      hint.className = "copy-hint";
      hint.hidden = true;
      button.parentNode.insertBefore(hint, button.nextSibling);
      offer(button, node, text, hint, "");
      return;
    }
    button.className = "copy";
    var label = document.createElement("span");
    label.className = "copy-label";
    label.textContent = "Copy";
    button.appendChild(glyph());
    button.appendChild(label);
    var box = node.closest(".install") || node.parentNode;
    box.appendChild(button);
    offer(button, node, text, null, "Copy");
  });
})();

// The client picker on /connect/: without the script, six in-page links over six
// stacked panels; with it, a tablist showing one panel. Left and Right move along
// the tiles and wrap, Home and End go to either end, and moving selects, as the
// WAI-ARIA tabs pattern with automatic activation does; Enter and Space select
// too. The fragment follows the selection through replaceState, so a link to a
// tab still opens it, and a page opened on one scrolls the picker into view. On a
// fresh load the browser scrolls to the fragment's panel after this script has
// run, so the picker is scrolled to again once the page has loaded. The tablist
// is named by the picker's heading.
(function () {
  if (!document.querySelector) return;
  var picker = document.querySelector("nav.picker");
  if (!picker) return;
  var list = picker.querySelector("ul");
  var tabs = [].slice.call(picker.querySelectorAll("a"));
  if (!list || tabs.length === 0) return;
  list.setAttribute("role", "tablist");
  if (document.getElementById("pick")) list.setAttribute("aria-labelledby", "pick");
  [].forEach.call(list.children, function (item) { item.setAttribute("role", "presentation"); });

  function slugOf(tab) { return tab.hash.slice(1); }

  function select(slug, focus) {
    tabs.forEach(function (tab) {
      var on = slugOf(tab) === slug;
      var panel = document.getElementById(slugOf(tab));
      tab.setAttribute("aria-selected", on ? "true" : "false");
      tab.tabIndex = on ? 0 : -1;
      if (panel) panel.hidden = !on;
      if (on && focus) tab.focus();
    });
  }

  function choose(slug, focus) {
    select(slug, focus);
    history.replaceState(null, "", "#" + slug);
  }

  function known(slug) {
    return tabs.some(function (tab) { return slugOf(tab) === slug; });
  }

  tabs.forEach(function (tab, at) {
    var slug = slugOf(tab);
    var panel = document.getElementById(slug);
    tab.id = "tab-" + slug;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", slug);
    if (panel) {
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
    }
    tab.addEventListener("click", function (event) {
      event.preventDefault();
      choose(slug, false);
    });
    tab.addEventListener("keydown", function (event) {
      var next = null;
      if (event.key === "ArrowRight") next = at + 1;
      else if (event.key === "ArrowLeft") next = at - 1;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      else if (event.key === " " || event.key === "Enter") next = at;
      if (next === null) return;
      event.preventDefault();
      next = (next + tabs.length) % tabs.length;
      choose(slugOf(tabs[next]), true);
    });
  });

  function fromHash(scroll) {
    var wanted = location.hash.slice(1);
    if (!known(wanted)) return false;
    select(wanted, false);
    var heading = document.getElementById("pick");
    if (scroll && heading) heading.scrollIntoView();
    return true;
  }

  if (!fromHash(true)) {
    select(slugOf(tabs[0]), false);
  } else if (document.readyState !== "complete") {
    window.addEventListener("load", function () {
      window.setTimeout(function () { fromHash(true); }, 0);
    });
  }
  window.addEventListener("hashchange", function () { fromHash(true); });
})();
