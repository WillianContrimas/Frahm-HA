const F = { PAUSE: 1, VOLUME_SET: 4, MUTE: 8, PREVIOUS: 16, NEXT: 32,
  ON: 128, OFF: 256, STEP: 1024, SOURCE: 2048, PLAY: 16384, EQ: 65536 };
const INPUTS = [["Bluetooth", "bluetooth"], ["AUX", "audio-input-rca"],
  ["Optical", "fiber-optic"], ["FM", "radio"], ["SD", "sd"], ["USB", "usb"]];
const VOLUME_MAX = 30;
const profiles = {
  normal: [0, 0, 0, 0, 0], pop: [-.2, .25, .42, .24, -.12],
  rock: [.52, .14, -.37, .08, .48], jazz: [.29, .06, -.19, .13, .4],
  classic: [.39, .14, -.02, .15, .35], country: [.09, -.12, .26, .26, -.04],
};
const icon = (name) => '<ha-icon icon="mdi:' + name + '"></ha-icon>';
const button = (id, name, glyph) => '<button type="button" id="' + id +
  '" aria-label="' + name + '" title="' + name + '">' + icon(glyph) + '</button>';
const supports = (attributes, feature) => Boolean((attributes.supported_features ?? 0) & feature);
const savedVolume = (attributes) => {
  const estimate = attributes.frahm_volume_estimate;
  if (Number.isInteger(estimate) && estimate >= 0 && estimate <= VOLUME_MAX) return estimate;
  const level = attributes.volume_level;
  return Number.isFinite(level) && level >= 0 && level <= 1
    ? Math.round(level * VOLUME_MAX) : null;
};

class FrahmAmplifierCard extends HTMLElement {
  #volumePreview = null;

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = [
      '<style>',
      `
:host { display: block; container-type: inline-size; }
ha-card {
  --surface: var(--ha-card-background, var(--card-background-color, var(--primary-background-color, Canvas)));
  --panel: var(--secondary-background-color, var(--primary-background-color, var(--surface)));
  --text: var(--primary-text-color, CanvasText);
  --muted: var(--secondary-text-color, var(--text));
  --icon: var(--state-icon-color, var(--muted));
  --accent: var(--accent-color, var(--primary-color, Highlight));
  --divider: var(--divider-color, var(--ha-card-border-color, var(--muted)));
  --border: var(--ha-card-border-color, var(--divider-color, transparent));
  --radius: var(--ha-card-border-radius, var(--ha-border-radius-md, 8px));
  --control-radius: var(--ha-border-radius-md, var(--radius));
  --success: var(--success-color, var(--ha-color-on-success-normal, var(--accent)));
  --warning: var(--warning-color, var(--ha-color-on-warning-normal, var(--muted)));
  --error: var(--error-color, var(--ha-color-on-danger-normal, var(--warning)));
  background: var(--surface);
  color: var(--text);
  font-family: var(--ha-font-family-body, var(--primary-font-family, inherit));
  border-color: var(--border);
  border-radius: var(--radius);
  box-shadow: var(--ha-card-box-shadow, none);
  padding: clamp(12px, 4cqw, 22px);
  overflow: hidden;
}
header, footer, .row, .display-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
header small { display: block; margin-top: 5px; color: var(--muted); font-size: clamp(.62rem, 2.5cqw, .8rem); }
.brand { display: block; width: clamp(110px, 47cqw, 190px); height: auto; color: var(--text); }
.wordmark { display: flex; gap: 8px; align-items: center; color: var(--text); font-weight: var(--ha-font-weight-bold, 700); }
button {
  background: var(--surface); color: var(--text); border: 1px solid var(--divider);
  border-radius: var(--control-radius); min-height: 44px; min-width: 0;
  padding: 0 9px; font: inherit; cursor: pointer;
}
button:disabled { color: var(--disabled-text-color, var(--muted)); opacity: .7; cursor: default; }
button:focus-visible, input:focus-visible { outline: 2px solid var(--primary-color, var(--accent)); outline-offset: 3px; }
ha-icon { --mdc-icon-size: 19px; color: var(--control-icon, var(--icon)); pointer-events: none; }
button:disabled { --control-icon: var(--disabled-text-color, var(--muted)); }
.power { width: 47px; height: 47px; border-radius: 50%; flex: none; }
.power[aria-pressed=true] { --control-icon: var(--success); border-color: var(--success); }
.power ha-icon { --mdc-icon-size: 25px; }
.display, .eq-screen, #settings {
  background: var(--panel); border: 1px solid var(--divider); border-radius: var(--radius);
}
.display { margin: 16px 0; padding: clamp(10px, 3cqw, 16px); }
.display-top, .display-meta, .scale { color: var(--muted); font-size: .73rem; letter-spacing: .08em; }
.readout { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: end; gap: 8px; margin: 8px 0 12px; }
.source { font-size: clamp(1.1rem, 6cqw, 2.45rem); font-weight: var(--ha-font-weight-bold, 700); line-height: 1.12; overflow-wrap: anywhere; }
.quantity { text-align: right; font-variant-numeric: tabular-nums; }
.quantity strong { display: block; font-size: clamp(1.7rem, 8cqw, 3rem); line-height: 1.1; }
.quantity small { letter-spacing: .13em; }
.display-meta { margin-top: 5px; }
.segments { display: grid; grid-template-columns: repeat(30, minmax(0, 1fr)); gap: clamp(1px, .65cqw, 4px); }
.segments span { height: clamp(7px, 2.5cqw, 14px); border-radius: var(--ha-border-radius-sm, 2px); background: var(--divider); }
.segments span.lit { background: var(--accent); }
.scale { display: flex; justify-content: space-between; margin-top: 6px; }
section + section, footer { border-top: 1px solid var(--divider); margin-top: 14px; padding-top: 12px; }
h2 { font-family: var(--ha-font-family-heading, inherit); font-size: .78rem; font-weight: var(--ha-font-weight-medium, 500); letter-spacing: .12em; margin: 0 0 8px; }
.row h2 { margin: 0; }
.grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
.grid button { display: flex; align-items: center; justify-content: center; gap: 5px; padding: 5px 3px; font-size: clamp(.68rem, 2.8cqw, .88rem); }
button[aria-pressed=true]:not(.power), .transport button:nth-child(2) {
  --control-icon: var(--accent);
  background: var(--panel);
  background: color-mix(in srgb, var(--accent) 14%, var(--panel));
  border-color: var(--accent);
}
.grid button[aria-pressed=true] { color: var(--text); opacity: 1; }
.grid ha-icon { --mdc-icon-size: clamp(13px, 4cqw, 20px); }
.volume { display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; align-items: center; gap: 6px; margin-top: 8px; }
.volume button, #gear { width: 44px; padding: 0; }
input[type=range] { width: 100%; min-width: 0; accent-color: var(--accent); margin: 0; }
.status {
  font-size: .75rem; text-align: right; color: var(--text);
  color: color-mix(in srgb, var(--text) 70%, var(--warning));
}
.status.good { color: color-mix(in srgb, var(--text) 70%, var(--success)); }
.transport { display: flex; align-items: center; justify-content: center; gap: 12px; }
.transport button { min-width: 48px; }
.transport button:nth-child(2) { border-radius: 50%; }
.eq-screen { padding: 9px; margin-bottom: 8px; }
#eq-next { width: 100%; }
#curve { display: block; width: 100%; height: 75px; }
#curve .grid-lines { fill: none; stroke: var(--divider); stroke-dasharray: 3 4; }
#curve-profile { fill: none; stroke: var(--accent); stroke-width: 3; vector-effect: non-scaling-stroke; }
.frequencies { display: flex; justify-content: space-between; gap: 2px; color: var(--muted); font-size: clamp(.55rem, 2.4cqw, .72rem); }
footer { font-size: .82rem; }
.network { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: var(--error); }
.dot.good { background: var(--success); }
#settings { padding: 10px; margin-top: 8px; }
#settings form { display: grid; gap: 8px; margin: 8px 0; }
#settings label { display: grid; grid-template-columns: 1fr 80px; align-items: center; gap: 8px; }
#settings input[type=number] {
  width: 100%; box-sizing: border-box; min-height: 36px; padding: 5px;
  border: 1px solid var(--divider); border-radius: var(--control-radius);
  background: var(--surface); color: var(--text); font: inherit;
}
#settings p { font-size: .8rem; margin: 7px 0; }
.actions { display: flex; flex-wrap: wrap; gap: 6px; }
#error { color: var(--text); color: color-mix(in srgb, var(--text) 70%, var(--error)); margin: 8px 0 0; }
[hidden] { display: none !important; }
`,
      '</style><ha-card>',
      '<header><div><span class="wordmark" id="wordmark">', icon("audio-video"), 'Frahm</span>',
      '<svg class="brand" id="brand" viewBox="0 0 375 58" role="img" aria-label="Frahm" hidden>',
      '<defs><filter id="logo-luminance" color-interpolation-filters="sRGB">',
      '<feColorMatrix type="saturate" values="0"/><feComponentTransfer>',
      '<feFuncR type="linear" slope="3.5" intercept="-0.7"/><feFuncG type="linear" slope="3.5" intercept="-0.7"/>',
      '<feFuncB type="linear" slope="3.5" intercept="-0.7"/></feComponentTransfer></filter>',
      '<mask id="logo-mask" maskUnits="userSpaceOnUse" x="0" y="0" width="375" height="58">',
      '<image id="logo" x="-50" y="-20" width="1064" height="1478" filter="url(#logo-luminance)"/>',
      '</mask></defs><rect width="375" height="58" fill="currentColor" mask="url(#logo-mask)"/></svg>',
      '<small id="subtitle">SLIM 4500 IoT · SMART AUDIO</small></div>',
      button("power","Power","power").replace('id="power"', 'id="power" class="power"'),'</header>',
      '<div class="display"><div class="display-top"><span>DIGITAL AUDIO SYSTEM</span><span id="wifi"></span></div>',
      '<div class="readout"><div><div class="source" id="source"></div><div class="display-meta" id="meta"></div></div><div class="quantity" aria-live="polite"><small id="level-label">VOL</small><strong id="level">--</strong></div></div>',
      '<div class="segments" id="segments" aria-hidden="true">','<span></span>'.repeat(30),'</div><div class="scale" aria-hidden="true"><span>00</span><span>30</span></div></div>',
      '<section><h2>INPUT SOURCE</h2><div class="grid" id="inputs"></div></section>',
      '<section><div class="row"><h2>MASTER VOLUME</h2><span class="status" id="calibration"></span></div><div class="volume">',
      button("down","Volume down","minus"),'<input id="slider" type="range" min="0" max="30" step="1" aria-label="Estimated volume">',
      button("up","Volume up","plus"),button("mute","Mute","volume-off"),'</div></section>',
      '<section id="playback" hidden><div class="transport">', button("previous","Previous","skip-previous"),
      button("play","Play or pause","play"),button("next","Next","skip-next"),'</div></section>',
      '<section id="eq-cycle" hidden><button type="button" id="eq-next" title="Advance to the next EQ preset">EQ</button></section>',
      '<section id="eq" hidden><h2>DIGITAL EQUALIZER</h2><div class="eq-screen"><strong id="preset"></strong>',
      '<svg id="curve" viewBox="0 0 500 90" preserveAspectRatio="none" role="img" aria-label="Illustrative preset curve">',
      '<path class="grid-lines" d="M10 0v88 M130 0v88 M250 0v88 M370 0v88 M490 0v88 M10 12h480 M10 33h480 M10 54h480 M10 75h480"/>',
      '<path id="curve-profile"/></svg><div class="frequencies" id="frequencies"><span>60 Hz</span><span>250 Hz</span><span>1 kHz</span><span>4 kHz</span><span>16 kHz</span></div></div>',
      '<div class="grid" id="presets"></div></section>',
      '<footer><div class="network"><span class="dot" id="dot"></span><span id="network"></span><span class="status" id="reconnect"></span></div>',
      button("gear","Volume settings","cog"),'</footer>',
      '<div id="settings" hidden><p>Enter the current amplifier volume to start tracking the level.</p>',
      '<form id="sync"><label>Physical volume <input id="reference" type="number" min="0" max="30" required></label><div><button>Synchronize</button></div></form>',
      '<form id="preferences"><label>Maximum volume <input id="limit" type="number" min="1" max="30" required></label>',
      '<label>Command interval (ms) <input id="delay" type="number" min="100" max="2000" required></label><div><button>Save settings</button></div></form>',
      '<div class="actions"><button type="button" id="invalidate">Invalidate calibration</button><button type="button" id="close">Close settings</button></div></div>',
      '<p id="error" role="alert" hidden></p></ha-card>',
    ].join("");
    this.inputButtons = new Map(INPUTS.map(([source, glyph], index) => {
      const node = this.addButton(this.el("inputs"), source, glyph);
      node.id = "input-" + index;
      node.onclick = () => this.call("select_source", { source });
      return [source, node];
    }));
    this.el("power").onclick = () => this.call(this.off ? "turn_on" : "turn_off");
    this.el("down").onclick = () => this.stepVolume("volume_down", "−1");
    this.el("up").onclick = () => this.stepVolume("volume_up", "+1");
    this.el("mute").onclick = () => {
      if (this.canToggleMute) {
        this.call("toggle_mute", {}, "frahm_amp");
      } else {
        this.call("volume_mute", { is_volume_muted: !this.muted });
      }
    };
    this.el("previous").onclick = () => this.call("media_previous_track");
    this.el("next").onclick = () => this.call("media_next_track");
    this.el("eq-next").onclick = () => this.call("cycle_eq", {}, "frahm_amp");
    this.el("play").onclick = () => this.call(this.live?.state === "playing" ? "media_pause" : "media_play");
    this.el("gear").onclick = () => this.toggleSettings(this.el("settings").hidden);
    this.el("close").onclick = () => { this.toggleSettings(false); this.el("gear").focus(); };
    this.el("invalidate").onclick = () => this.call("invalidate_volume", {}, "frahm_amp");
    this.el("logo").onerror = () => {
      this.el("brand").setAttribute("hidden", "");
      this.el("wordmark").hidden = false;
    };
    this.el("sync").onsubmit = (event) => {
      event.preventDefault();
      this.call("synchronize_volume", { level: this.el("reference").valueAsNumber }, "frahm_amp");
    };
    this.el("preferences").onsubmit = (event) => {
      event.preventDefault();
      this.call("configure_volume", {
        limit: this.el("limit").valueAsNumber, delay_ms: this.el("delay").valueAsNumber,
      }, "frahm_amp");
    };
    this.el("slider").oninput = () => { this.#volumePreview = this.el("slider").valueAsNumber; this.render(); };
    this.el("slider").onchange = () => this.commitSlider();
    this.el("slider").onpointercancel = () => {
      clearTimeout(this.sliderTimer);
      this.#volumePreview = null;
      this.lastStep = null;
      this.render();
    };
  }

  el(id) { return this.shadowRoot.getElementById(id); }

  addButton(parent, text, glyph) {
    const node = document.createElement("button");
    node.type = "button";
    if (glyph) node.innerHTML = icon(glyph);
    node.append(document.createTextNode(text));
    parent.append(node);
    return node;
  }

  static getConfigElement() { return document.createElement("frahm-amplifier-card-editor"); }
  static getStubConfig(hass) {
    const entities = Object.values(hass?.states ?? {}).filter((state) => state.entity_id.startsWith("media_player."));
    const frahm = entities.find((state) => state.attributes.frahm_volume_limit !== undefined);
    return { entity: (frahm ?? entities[0])?.entity_id };
  }
  getCardSize() { return this.el("settings").hidden ? 6 : 10; }

  setConfig(config) {
    if (!config.entity?.startsWith("media_player.")) throw new Error("Choose a Frahm media player.");
    if (this.config?.entity !== config.entity) {
      clearTimeout(this.sliderTimer);
      this.#volumePreview = null;
      this.lastStep = null;
      this.last = null;
    }
    this.config = config;
    const logo = config.logo_url;
    if (this.logo !== logo) {
      this.logo = logo;
      this.el("brand").toggleAttribute("hidden", !logo);
      this.el("wordmark").hidden = Boolean(logo);
      if (logo) this.el("logo").setAttribute("href", logo);
      else this.el("logo").removeAttribute("href");
    }
    this.render();
  }

  set hass(hass) { this._hass = hass; this.render(); }

  connectedCallback() {
    this.render();
  }

  disconnectedCallback() {
    clearTimeout(this.sliderTimer);
    this.#volumePreview = null;
  }

  toggleSettings(open) {
    const attrs = this.live?.attributes ?? {};
    this.el("settings").hidden = !open;
    this.el("gear").setAttribute("aria-expanded", String(open));
    if (open) {
      this.el("limit").value = attrs.frahm_volume_limit ?? 30;
      this.el("delay").value = attrs.frahm_volume_delay_ms ?? 200;
      this.el("reference").value = savedVolume(attrs) ?? "";
    }
  }

  commitSlider() {
    clearTimeout(this.sliderTimer);
    const target = this.el("slider").valueAsNumber;
    this.sliderTimer = setTimeout(() => {
      this.#volumePreview = null;
      if (this.isConnected && !this.el("slider").disabled) {
        this.call("volume_set", { volume_level: target / VOLUME_MAX });
      }
      this.render();
    }, 160);
  }

  async stepVolume(action, step) {
    const entity = this.config.entity;
    if (await this.call(action) && entity === this.config.entity) {
      this.lastStep = step;
      this.render();
    }
  }

  render() {
    if (!this.config || !this._hass) return;
    this.live = this._hass.states[this.config.entity];
    const offline = this._hass.connected === false || !this.live ||
      ["unknown", "unavailable"].includes(this.live.state);
    if (!offline) this.last = this.live;
    const entity = offline ? this.last ?? this.live : this.live;
    const attrs = entity?.attributes ?? {};
    const source = attrs.source;
    this.off = entity?.state === "off";
    const busy = offline || Boolean(this.pending);
    const disabled = busy || this.off;
    const can = (feature) => supports(attrs, feature);
    const canMute = can(F.MUTE);
    this.canToggleMute = attrs.frahm_mute_toggle === true;
    this.muted = canMute && attrs.is_volume_muted === true;
    const ref = savedVolume(attrs);
    const limit = attrs.frahm_volume_limit ?? VOLUME_MAX;
    const level = offline ? ref : this.#volumePreview ?? ref;
    if (Number.isInteger(ref) || offline) this.lastStep = null;
    this.el("subtitle").textContent = this.config.name || "SLIM 4500 IoT · SMART AUDIO";
    this.el("source").textContent = this.off ? "STANDBY" : (source || "NO INPUT").toUpperCase();
    this.el("meta").textContent = [attrs.sound_mode && "EQ · " + attrs.sound_mode.toUpperCase(),
      this.muted && "MUTED", offline && this.last && "LAST KNOWN"].filter(Boolean).join(" · ");
    this.el("wifi").innerHTML = icon(offline ? "wifi-off" : "wifi");
    this.el("wifi").title = offline ? "Offline" : "Online";
    this.el("level-label").textContent = this.lastStep ? "LAST STEP" : "VOL";
    this.el("level").textContent = Number.isInteger(level) ? String(level).padStart(2, "0") : this.lastStep ?? "--";
    Array.from(this.el("segments").children).forEach((node, index) => {
      node.classList.toggle("lit", Number.isInteger(level) && index < level);
    });
    this.el("power").setAttribute("aria-pressed", String(Boolean(entity && !this.off && !offline)));
    this.el("power").disabled = busy || !can(this.off ? F.ON : F.OFF);
    const availableSources = attrs.source_list ?? [];
    for (const [name, node] of this.inputButtons) {
      node.setAttribute("aria-pressed", String(source === name));
      node.disabled = disabled || !can(F.SOURCE) || !availableSources.includes(name);
    }
    this.el("slider").disabled = disabled || !Number.isInteger(ref) || !can(F.VOLUME_SET);
    this.el("slider").title = !can(F.VOLUME_SET) ? "This integration version supports relative volume only"
      : !Number.isInteger(ref) ? "Open volume settings and synchronize the physical volume first"
        : "Estimated volume";
    this.el("slider").max = limit;
    this.el("slider").value = Math.min(level ?? 0, limit);
    this.el("down").disabled = disabled || !can(F.STEP);
    this.el("up").disabled = disabled || !can(F.STEP) ||
      (Number.isInteger(ref) ? ref >= limit : limit < VOLUME_MAX);
    this.el("mute").disabled = disabled || !(canMute || this.canToggleMute);
    const muteLabel = this.canToggleMute ? "Toggle mute" : canMute ? "Mute" : "Mute control is unavailable";
    this.el("mute").title = muteLabel;
    this.el("mute").setAttribute("aria-label", muteLabel);
    if (canMute && !this.canToggleMute) {
      this.el("mute").setAttribute("aria-pressed", String(this.muted));
    } else {
      this.el("mute").removeAttribute("aria-pressed");
    }
    this.el("calibration").textContent = Number.isInteger(ref) ? "Calibrated" : "Reference unknown";
    this.el("calibration").classList.toggle("good", Number.isInteger(ref));
    this.el("network").textContent = offline ? "Tuya LAN · Offline" : "Tuya LAN · Online";
    this.el("reconnect").textContent = offline && this.live?.state === "unavailable" ? "Reconnecting..." : "";
    this.el("dot").classList.toggle("good", !offline);
    for (const node of this.el("settings").querySelectorAll("form button, #invalidate")) {
      node.disabled = busy || attrs.frahm_volume_limit === undefined;
    }
    this.renderPlayback(source, can, disabled);
    this.el("eq-cycle").hidden = attrs.frahm_eq_cycle !== true;
    this.el("eq-next").disabled = disabled || attrs.frahm_eq_cycle !== true;
    this.renderEqualizer(attrs, can, disabled);
  }

  renderPlayback(source, can, disabled) {
    const fm = source === "FM";
    const trackSource = ["Bluetooth", "SD", "USB"].includes(source);
    const previous = can(F.PREVIOUS);
    const next = can(F.NEXT);
    const playing = this.live?.state === "playing";
    const play = trackSource && can(playing ? F.PAUSE : F.PLAY);
    this.el("playback").hidden = !(trackSource || fm) || !(previous || next || play);
    this.el("previous").hidden = !previous;
    this.el("next").hidden = !next;
    this.el("previous").disabled = this.el("next").disabled = disabled;
    this.el("play").hidden = !fm && !play;
    this.el("play").disabled = disabled || fm;
    const label = fm ? "Radio" : playing ? "Pause" : "Play";
    this.el("play").innerHTML = icon(label.toLowerCase());
    this.el("play").setAttribute("aria-label", label);
    for (const key of ["previous", "next"]) {
      const label = (key === "previous" ? "Previous" : "Next") + (fm ? " station" : " track");
      this.el(key).setAttribute("aria-label", label);
      this.el(key).title = label;
    }
  }

  renderEqualizer(attrs, can, disabled) {
    const modes = attrs.sound_mode_list ?? [];
    const current = attrs.sound_mode;
    this.el("eq").hidden = !modes.length && !current;
    if (this.el("eq").hidden) return;
    this.el("preset").textContent = current?.toUpperCase() || "Preset unavailable";
    const key = JSON.stringify(modes);
    if (key !== this.modeKey) {
      this.modeKey = key;
      this.el("presets").replaceChildren();
      for (const mode of modes) {
        const node = this.addButton(this.el("presets"), mode);
        node.onclick = () => this.call("select_sound_mode", { sound_mode: mode });
      }
    }
    Array.from(this.el("presets").children).forEach((node, index) => {
      node.disabled = disabled || !can(F.EQ);
      node.setAttribute("aria-pressed", String(modes[index] === current));
    });
    const profile = profiles[current?.toLowerCase()];
    this.el("curve").toggleAttribute("hidden", !profile);
    this.el("frequencies").hidden = !profile;
    if (!profile) return;
    let path = "M10 " + (46 - profile[0] * 54);
    for (let index = 1; index < profile.length; index += 1) {
      const x = 10 + 120 * index;
      const y = 46 - profile[index] * 54;
      path += ` C${x - 60} ${46 - profile[index - 1] * 54}, ${x - 60} ${y}, ${x} ${y}`;
    }
    this.el("curve-profile").setAttribute("d", path);
  }

  async call(action, data = {}, domain = "media_player") {
    if (this.pending) return;
    this.pending = true;
    this.el("error").hidden = true;
    this.render();
    try {
      await this._hass.callService(domain, action, { ...data, entity_id: this.config.entity });
      return true;
    } catch (error) {
      this.el("error").textContent = error?.message || "Amplifier command failed.";
      this.el("error").hidden = false;
    } finally {
      this.pending = false;
      this.render();
    }
  }
}

class FrahmAmplifierCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.picker = document.createElement("ha-entity-picker");
    this.picker.label = "Frahm media player";
    this.picker.includeDomains = ["media_player"];
    this.shadowRoot.append(this.picker);
    this.picker.addEventListener("value-changed", (event) => {
      const entity = event.detail.value;
      if (!entity || entity === this.config?.entity) return;
      this.config = { ...this.config, entity };
      this.dispatchEvent(new CustomEvent("config-changed", {
        detail: { config: this.config }, bubbles: true, composed: true,
      }));
    });
  }

  set hass(hass) { this.picker.hass = hass; }
  setConfig(config) { this.config = config; this.picker.value = config.entity ?? ""; }
}

if (!customElements.get("frahm-amplifier-card")) {
  customElements.define("frahm-amplifier-card-editor", FrahmAmplifierCardEditor);
  customElements.define("frahm-amplifier-card", FrahmAmplifierCard);
  window.customCards ??= [];
  window.customCards.push({
    type: "frahm-amplifier-card", name: "Frahm Amplifier",
    description: "Hi-Fi control panel for the Frahm 4500 IoT",
  });
}
