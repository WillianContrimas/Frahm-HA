const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const source = readFileSync(join(__dirname, "../custom_components/frahm_amp/frontend/frahm-amplifier-card.js"), "utf8");

function renderCard(attributes) {
  const registry = new Map();
  const nodes = new Map();
  const node = () => ({
    children: [],
    classList: { toggle(key, on) { this[key] = on; } },
    append(child) { this.children.push(child); },
    setAttribute(key, value) { this[key] = value; },
    removeAttribute(key) { delete this[key]; },
    toggleAttribute(key, value) { this[key] = value; },
    replaceChildren() { this.children = []; },
    querySelectorAll() { return []; },
  });
  const el = (key) => {
    if (!nodes.has(key)) nodes.set(key, node());
    return nodes.get(key);
  };
  el("segments").children = Array.from({ length: 30 }, node);
  vm.runInNewContext(source, {
    HTMLElement: class { attachShadow() { this.shadowRoot = { getElementById: el }; } },
    document: { createElement: node, createTextNode: (text) => text },
    window: {},
    customElements: { get: (key) => registry.get(key), define: (key, value) => registry.set(key, value) },
    setTimeout, clearTimeout,
  });
  const card = new (registry.get("frahm-amplifier-card"))();
  card.isConnected = true;
  card.setConfig({ entity: "media_player.frahm" });
  const actions = [];
  const entity = { state: "on", attributes };
  card.hass = { states: { "media_player.frahm": entity }, callService: async (...args) => actions.push(args) };
  return { card, el, entity, actions };
}

test("the bundled card enables verified sources and stateless mute", async () => {
  const { card, el, entity, actions } = renderCard({
    source: "Optical",
    source_list: ["Bluetooth", "AUX", "Optical", "FM", "USB"],
    supported_features: 2048,
    frahm_mute_toggle: true,
  });
  assert.equal(card.inputButtons.get("Bluetooth").disabled, false);
  assert.equal(card.inputButtons.get("SD").disabled, true);
  assert.equal(el("mute").disabled, false);
  assert.equal(el("mute")["aria-pressed"], undefined);
  el("mute").onclick();
  await Promise.resolve();
  assert.equal(actions[0][0], "frahm_amp");
  assert.equal(actions[0][1], "toggle_mute");
  assert.equal(actions[0][2].entity_id, "media_player.frahm");
  entity.state = "unavailable";
  card.render();
  assert.equal(el("mute").disabled, true);
});

test("relative feedback and a synchronized 30-segment volume meter", async () => {
  const { card, el, entity } = renderCard({ supported_features: 1028, frahm_volume_limit: 30 });
  assert.equal(el("slider").disabled, true);
  await el("up").onclick();
  assert.equal(el("level").textContent, "+1");
  entity.attributes.frahm_volume_estimate = 12;
  card.render();
  assert.equal(el("level").textContent, "12");
  assert.equal(el("segments").children.length, 30);
  assert.equal(el("segments").children.filter((item) => item.classList.lit).length, 12);
  assert.equal(el("slider").disabled, false);
});

test("reopening the card restores volume from Home Assistant without moving the slider", async () => {
  const state = { supported_features: 1028, frahm_volume_limit: 30, volume_level: 8 / 30 };
  const { card, el, entity, actions } = renderCard(state);
  assert.equal(el("level").textContent, "08");
  assert.equal(el("slider").value, 8);
  assert.equal(el("segments").children.filter((item) => item.classList.lit).length, 8);
  assert.equal(actions.length, 0);
  el("slider").valueAsNumber = 4;
  el("slider").oninput();
  assert.equal(el("level").textContent, "04");
  card.disconnectedCallback();
  // Lovelace assigns a boolean preview flag when attaching a card.
  card.preview = false;
  card.connectedCallback();
  assert.equal(el("level").textContent, "08");
  await el("down").onclick();
  assert.equal(actions[0][1], "volume_down");
  entity.attributes = { ...state, volume_level: 7 / 30 };
  card.render();
  assert.equal(el("level").textContent, "07");
  assert.equal(el("segments").children.filter((item) => item.classList.lit).length, 7);
  const reopened = renderCard(entity.attributes);
  reopened.card.preview = false;
  reopened.card.connectedCallback();
  assert.equal(reopened.el("level").textContent, "07");
  assert.equal(reopened.actions.length, 0);
});

test("zero is a real reference and a missing reference stays unknown", () => {
  const { card, el, entity } = renderCard({ supported_features: 1028, frahm_volume_estimate: 0 });
  assert.equal(el("level").textContent, "00");
  assert.equal(el("slider").disabled, false);
  entity.attributes.frahm_volume_estimate = null;
  card.render();
  assert.equal(el("level").textContent, "--");
  assert.equal(el("slider").disabled, true);
});

test("EQ and playback are supplied by advertised entity capabilities", () => {
  const { el } = renderCard({
    source: "USB", source_list: ["USB"], sound_mode: "Rock",
    sound_mode_list: ["Normal", "Rock"], supported_features: 2048 | 65536 | 16 | 32 | 16384,
  });
  assert.equal(el("playback").hidden, false);
  assert.equal(el("eq").hidden, false);
  assert.match(el("curve-profile").d, /^M10 /);
  assert.equal(el("presets").children.length, 2);
});

test("the verified EQ button sends one cycle action and stays disabled in standby", async () => {
  const { card, el, entity, actions } = renderCard({ frahm_eq_cycle: true });
  assert.equal(el("eq-cycle").hidden, false);
  assert.equal(el("eq-next").disabled, false);
  assert.equal(el("eq").hidden, true);
  el("eq-next").onclick();
  await Promise.resolve();
  assert.equal(actions.length, 1);
  assert.equal(actions[0][0], "frahm_amp");
  assert.equal(actions[0][1], "cycle_eq");
  entity.state = "off";
  card.render();
  assert.equal(el("eq-next").disabled, true);
});
