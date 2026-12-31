/* global gradioApp, updateInput, onUiLoaded, onAfterUiUpdate, onUiUpdate */
(function () {
  function root() {
    try {
      if (typeof gradioApp === "function") return gradioApp();
    } catch (_) {}
    return document;
  }

  function find(sel) {
    var r = root();
    return (r && r.querySelector(sel)) || document.querySelector(sel);
  }

  function byId(id) {
    var r = root();
    if (r && r.getElementById) {
      var el = r.getElementById(id);
      if (el) return el;
    }
    return document.getElementById(id);
  }

  function mainPrompt(kind, neg) {
    var id = kind + (neg ? "_neg_prompt" : "_prompt");
    return (
      find("#" + id + " textarea") ||
      find("#" + id + " > label > textarea") ||
      find("#" + id + " textarea.scroll-hide") ||
      find("#" + id + " input") ||
      find("#" + id + " [contenteditable='true']")
    );
  }

  function writeArea(el, value) {
    if (!el) return false;
    var v = value == null ? "" : String(value);
    try {
      el.focus();
    } catch (_) {}
    if (el.isContentEditable) {
      el.textContent = v;
    } else {
      el.value = v;
      try {
        var proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
        var desc = Object.getOwnPropertyDescriptor(proto, "value");
        if (desc && desc.set) desc.set.call(el, v);
      } catch (_) {}
    }
    try {
      if (typeof updateInput === "function") updateInput(el);
    } catch (_) {}
    try {
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    } catch (_) {}
    return true;
  }

  var prefs = { txt2img: { stay: false, enabled: true }, img2img: { stay: false, enabled: true } };
  var loadedPrefs = null;

  function applyLoadedPrefs() {
    if (!loadedPrefs) return;
    ["txt2img", "img2img"].forEach(function (kind) {
      var line = byId("inigo_status_line_" + kind);
      if (!line || line.dataset.inigoPrefStatus) return;
      line.dataset.inigoPrefStatus = "1";
      if (typeof loadedPrefs.stay === "boolean") prefs[kind].stay = loadedPrefs.stay;
      if (typeof loadedPrefs.enabled === "boolean") prefs[kind].enabled = loadedPrefs.enabled;
      if (prefs[kind].enabled === false) setStatus(kind, STATUS_OFF);
      else if (prefs[kind].stay) setStatus(kind, STATUS_STAY);
    });
  }
  var STATUS_READY = "Generate rolls a new scene for each image. Write scene fills the box and does not start a job.";
  var STATUS_STAY = "Keep this scene is on. Generate will reuse this prompt.";
  var STATUS_ROLL = "Keep this scene is off. Generate will roll a new scene.";
  var STATUS_OFF = "Inigo is off. Generate keeps your prompt and LoRAs.";

  function findCheckbox(id) {
    var wrap = byId(id);
    if (wrap) {
      var el = wrap.querySelector("input[type=checkbox]");
      if (el) return el;
    }
    return (
      find("#" + id + " input[type=checkbox]") ||
      document.querySelector('input[type=checkbox][id="' + id + '"]') ||
      null
    );
  }

  function isChecked(id, fallback) {
    var el = findCheckbox(id);
    if (el) return !!el.checked;
    var wrap = byId(id);
    if (!wrap) return fallback;
    var aria =
      wrap.getAttribute("aria-checked") ||
      (wrap.querySelector("[aria-checked]") || {}).getAttribute?.("aria-checked");
    if (aria === "true") return true;
    if (aria === "false") return false;
    if (wrap.classList && wrap.classList.contains("selected")) return true;
    return fallback;
  }

  function stayOn(kind) {
    // Missing DOM must keep the last known Stay — never invent false on Generate.
    return isChecked("inigo_stay_" + kind, !!(prefs[kind] && prefs[kind].stay));
  }

  function enabledOn(kind) {
    return isChecked("inigo_enabled_" + kind, prefs[kind] && prefs[kind].enabled === false ? false : true);
  }

  function postPrefs(kind) {
    var body = {
      tab: kind,
      stay: stayOn(kind),
      enabled: enabledOn(kind),
    };
    prefs[kind] = { stay: body.stay, enabled: body.enabled };
    var payload = JSON.stringify(body);
    try {
      if (navigator.sendBeacon) {
        navigator.sendBeacon("/inigo/prefs", new Blob([payload], { type: "application/json" }));
      }
    } catch (_) {}
    fetch("/inigo/prefs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: payload,
    }).catch(function () {});
    if (!body.enabled) setStatus(kind, STATUS_OFF);
    else if (body.stay) setStatus(kind, STATUS_STAY);
    else setStatus(kind, STATUS_ROLL);
  }

  function watchPrefs(kind) {
    ["inigo_stay_" + kind, "inigo_enabled_" + kind].forEach(function (id) {
      var wrap = byId(id) || findCheckbox(id);
      if (!wrap || wrap.dataset.inigoPref) return;
      wrap.dataset.inigoPref = "1";
      var sync = function () {
        setTimeout(function () {
          postPrefs(kind);
        }, 0);
      };
      wrap.addEventListener("click", sync, true);
      wrap.addEventListener("change", sync, true);
      wrap.addEventListener("input", sync, true);
    });
  }

  function radioValue(id, fallback) {
    var wrap = byId(id);
    if (!wrap) return fallback;
    var el = wrap.querySelector("input:checked");
    if (!el) return fallback;
    var lab = el.closest("label");
    var t = lab ? String(lab.textContent || "").trim() : "";
    return t || fallback;
  }

  function dropdownValue(id, fallback) {
    var wrap = byId(id);
    if (!wrap) return fallback;
    var input = wrap.querySelector("input");
    if (input && String(input.value || "").trim()) return String(input.value).trim();
    var span = wrap.querySelector(".wrap-inner .secondary-wrap span, .single-select, [class*='value']");
    if (span && span.textContent) return String(span.textContent).trim();
    return fallback;
  }

  function partsValue(id) {
    var wrap = byId(id);
    if (!wrap) return [];
    var out = [];
    wrap.querySelectorAll("input[type=checkbox]:checked").forEach(function (el) {
      var lab = el.closest("label");
      var t = lab ? String(lab.textContent || "").trim() : "";
      if (t) out.push(t);
    });
    var nsfwBits = ["NSFW act", "Fluids", "Toy", "BDSM", "Nudity"];
    var kind = id.replace(/^inigo_parts_/, "");
    var mode = radioValue("inigo_mode_" + kind, "sfw");
    if (mode === "nsfw" && !nsfwBits.some(function (k) { return out.indexOf(k) >= 0; })) {
      nsfwBits.forEach(function (k) { out.push(k); });
    }
    return out;
  }

  function setStatus(kind, msg) {
    var el =
      byId("inigo_status_line_" + kind) ||
      (byId("inigo_status_" + kind) && byId("inigo_status_" + kind).querySelector(".inigo-status, p, span"));
    if (!el) return;
    el.textContent = msg || "";
  }

  function writeMain(kind, pos, neg) {
    var ok = writeArea(mainPrompt(kind, false), pos);
    var incNeg = isChecked("inigo_incneg_" + kind, true);
    if (incNeg) writeArea(mainPrompt(kind, true), neg || "");
    console.log("[Inigo] wrote main", kind, "ok=", ok, "len=", (pos || "").length);
    if (ok) setStatus(kind, "Wrote " + (pos || "").length + " chars to " + kind + " prompt box");
    else setStatus(kind, "Could not find the " + kind + " prompt box");
    return ok;
  }

  function collectBody(kind, extra) {
    var body = {
      tab: kind,
      subject: radioValue("inigo_subject_" + kind, "female"),
      mode: radioValue("inigo_mode_" + kind, "sfw"),
      character: dropdownValue("inigo_character_" + kind, "(random)"),
      setting: dropdownValue("inigo_setting_" + kind, "(random)"),
      pose: dropdownValue("inigo_pose_" + kind, "(random)"),
      arms: dropdownValue("inigo_arms_" + kind, "(random)"),
      legs: dropdownValue("inigo_legs_" + kind, "(random)"),
      action: dropdownValue("inigo_action_" + kind, "(random)"),
      framing: dropdownValue("inigo_framing_" + kind, "(random)"),
      angle: dropdownValue("inigo_angle_" + kind, "(random)"),
      gaze: dropdownValue("inigo_gaze_" + kind, "(random)"),
      lighting: dropdownValue("inigo_light_" + kind, "(random)"),
      expression: dropdownValue("inigo_expr_" + kind, "(random)"),
      outfit: dropdownValue("inigo_outfit_" + kind, "(random)"),
      scenario: dropdownValue("inigo_scen_" + kind, "(random)"),
      act: dropdownValue("inigo_act_" + kind, "(random)"),
      position: dropdownValue("inigo_npos_" + kind, "(random)"),
      fluids: dropdownValue("inigo_fluid_" + kind, "(random)"),
      toy: dropdownValue("inigo_toy_" + kind, "(none)"),
      bdsm: dropdownValue("inigo_bdsm_" + kind, "(none)"),
      nudity: dropdownValue("inigo_nude_" + kind, "(random)"),
      add_in: isChecked("inigo_addin_" + kind, true),
      include_neg: isChecked("inigo_incneg_" + kind, true),
      atmosphere: isChecked("inigo_atmos_" + kind, true),
      perfect_image: isChecked("inigo_perfect_" + kind, true),
      outfit_scope: dropdownValue("inigo_scope_" + kind, "any"),
      nsfw_bias: dropdownValue("inigo_bias_" + kind, "balanced"),
      model_profile: dropdownValue("inigo_profile_" + kind, "illustrious: Illustrious / NoobAI"),
      always_include: (function () {
        var el = document.querySelector("#inigo_always_" + kind + " textarea, #inigo_always_" + kind + " input");
        return el ? el.value || "" : "";
      })(),
      always_exclude: (function () {
        var el = document.querySelector("#inigo_exclude_" + kind + " textarea, #inigo_exclude_" + kind + " input");
        return el ? el.value || "" : "";
      })(),
      use_default_outfit: isChecked("inigo_defaultfit_" + kind, true),
      story_scenes: isChecked("inigo_story_" + kind, true),
      story_genre: dropdownValue("inigo_genre_" + kind, "any"),
      costume_role: dropdownValue("inigo_role_" + kind, "(none)"),
      parts: partsValue("inigo_parts_" + kind),
      current_pos: (mainPrompt(kind, false) || {}).value || "",
      current_neg: (mainPrompt(kind, true) || {}).value || "",
    };
    if (extra) Object.keys(extra).forEach(function (k) { body[k] = extra[k]; });
    return body;
  }

  function generateAndWrite(kind, extra) {
    return fetch("/inigo/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectBody(kind, extra)),
    })
      .then(function (r) {
        return r.json().then(function (j) {
          if (!r.ok) throw new Error((j && j.error) || ("HTTP " + r.status));
          return j;
        }).catch(function (e) {
          if (!r.ok) throw new Error("HTTP " + r.status);
          throw e;
        });
      })
      .then(function (j) {
        if (!j || !j.prompt) throw new Error("empty prompt");
        writeMain(kind, j.prompt, j.negative || "");
        if (j.qa && (j.qa.story || (j.qa.enabled && j.qa.grade))) {
          var bits = ["Wrote " + (j.prompt || "").length + " chars"];
          if (j.qa.story) bits.push(j.qa.story);
          if (j.qa.enabled && j.qa.grade) bits.push("Perfect Image " + j.qa.grade + " (" + j.qa.score + ")");
          setStatus(kind, bits.join(" · "));
        }
        return j;
      });
  }

  function pullLast(kind) {
    return fetch("/inigo/last-applied")
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (j) {
        if (!enabledOn(kind)) return null;
        if (!j || !j.prompt) return null;
        writeMain(kind, j.prompt, j.negative || "");
        var n = Number(j.batch || 1);
        var uniq = Number(j.unique || n);
        if (n > 1) {
          setStatus(kind, "Rolled " + uniq + " unique prompt" + (uniq === 1 ? "" : "s") + " — box shows #1");
        }
        return j;
      })
      .catch(function () {
        return null;
      });
  }

  function hookButton(id, handler) {
    var wrap = byId(id);
    if (!wrap || wrap.dataset.inigoHook) return;
    wrap.dataset.inigoHook = "1";
    wrap.addEventListener("click", handler, true);
    var inner = wrap.querySelector("button");
    if (inner && inner !== wrap) inner.addEventListener("click", handler, true);
  }

  function hookApply(kind) {
    hookButton("inigo_put_" + kind, function (e) {
      if (!enabledOn(kind)) {
        setStatus(kind, STATUS_OFF);
        if (e && e.preventDefault) e.preventDefault();
        return;
      }
      generateAndWrite(kind).catch(function (err) {
        console.warn("[Inigo] Write scene failed", err);
        setStatus(kind, "Write scene failed. See the browser console.");
      });
    });
    hookButton("inigo_newpose_" + kind, function (e) {
      if (!enabledOn(kind)) {
        setStatus(kind, STATUS_OFF);
        if (e && e.preventDefault) e.preventDefault();
        return;
      }
      generateAndWrite(kind, { pose_only: true }).catch(function (err) {
        console.warn("[Inigo] New pose failed", err);
        setStatus(kind, "New pose failed. See the browser console.");
      });
    });
  }

  function hookGenerate(id, kind) {
    hookButton(id, function () {
      // Do not postPrefs here. A bad checkbox read was posting stay:false
      // and wiping Stay as Forge started the job.
      if (!enabledOn(kind)) {
        console.log("[Inigo] disabled — leaving the prompt box, LoRAs, and options alone");
        setStatus(kind, STATUS_OFF);
        return;
      }
      if (stayOn(kind)) {
        console.log("[Inigo] Keep this scene — not rewriting prompt box");
        setStatus(kind, STATUS_STAY);
        return;
      }
      // before_process rolls one unique prompt per batch image; box shows #1.
      setTimeout(function () {
        if (!enabledOn(kind) || stayOn(kind)) return;
        pullLast(kind);
      }, 280);
      setTimeout(function () {
        if (!enabledOn(kind) || stayOn(kind)) return;
        pullLast(kind);
      }, 900);
    });
  }

  function currentTab() {
    var img = find("#tab_img2img");
    if (img && img.style && img.style.display !== "none" && img.offsetParent !== null) return "img2img";
    return "txt2img";
  }

  function syncModeClass(kind) {
    var acc = byId("inigo_acc_" + kind);
    if (!acc) return;
    var nsfw = radioValue("inigo_mode_" + kind, "sfw") === "nsfw";
    acc.classList.toggle("inigo-mode-sfw", !nsfw);
    acc.classList.toggle("inigo-mode-nsfw", nsfw);
  }

  function watchMode(kind) {
    var wrap = byId("inigo_mode_" + kind);
    if (!wrap || wrap.dataset.inigoMode) return;
    wrap.dataset.inigoMode = "1";
    var sync = function () {
      setTimeout(function () {
        syncModeClass(kind);
      }, 0);
    };
    wrap.addEventListener("click", sync, true);
    wrap.addEventListener("change", sync, true);
    syncModeClass(kind);
  }

  function bind() {
    hookApply("txt2img");
    hookApply("img2img");
    hookGenerate("txt2img_generate", "txt2img");
    hookGenerate("img2img_generate", "img2img");
    watchPrefs("txt2img");
    watchPrefs("img2img");
    watchMode("txt2img");
    watchMode("img2img");
    if (!document.documentElement.dataset.inigoPrefDoc) {
      document.documentElement.dataset.inigoPrefDoc = "1";
      document.addEventListener(
        "change",
        function (e) {
          var t = e.target;
          if (!t || t.type !== "checkbox") return;
          // Gradio puts a random id on the <input>. Walk up to the elem_id.
          var parts = [];
          var n = t;
          while (n && n !== document) {
            if (n.id) parts.push(n.id);
            n = n.parentElement;
          }
          var scope = parts.join(" ");
          var kind = /img2img/.test(scope) ? "img2img" : /txt2img/.test(scope) ? "txt2img" : "";
          if (!kind) return;
          if (/inigo_stay_/.test(scope)) {
            prefs[kind].stay = !!t.checked;
            postPrefs(kind);
          } else if (/inigo_enabled_/.test(scope)) {
            prefs[kind].enabled = !!t.checked;
            postPrefs(kind);
          }
        },
        true
      );
    }
    // Once. Repeating this on every Gradio refresh wiped "Wrote N chars".
    if (!loadedPrefs) {
      if (!document.documentElement.dataset.inigoPrefsOnce) {
        document.documentElement.dataset.inigoPrefsOnce = "1";
        fetch("/inigo/prefs")
          .then(function (r) {
            return r.ok ? r.json() : null;
          })
          .then(function (j) {
            loadedPrefs = j || {};
            applyLoadedPrefs();
          })
          .catch(function () {
            loadedPrefs = {};
          });
      }
    } else {
      applyLoadedPrefs();
    }
    window.inigoForceApply = function (kind, extra) {
      kind = kind || currentTab();
      return generateAndWrite(kind, extra);
    };
  }

  if (typeof onUiLoaded === "function") onUiLoaded(bind);
  // Once the page has settled. onUiUpdate runs for every little change, all through a picture being made.
  if (typeof onAfterUiUpdate === "function") onAfterUiUpdate(bind);
  else if (typeof onUiUpdate === "function") onUiUpdate(bind);
  setTimeout(bind, 600);
  setTimeout(bind, 2000);
})();
