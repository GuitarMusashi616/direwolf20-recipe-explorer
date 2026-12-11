// Mock of the small KubeJS API surface used by this pack's scripts.
// Records recipe additions/removals/replacements and tag edits, so the
// Python build can apply them on top of the recipes found in the mod jars.
(function () {
  const OUT = { recipes: [], removes: [], replaceInput: [], replaceOutput: [], tags: [], errors: [] };
  window.__KJS = OUT;
  const LOADED = new Set(window.__LOADED_MODS || []);

  function stack(x, count) {
    if (x && x.__stack) return x;
    if (typeof x === 'string') {
      let m = x.match(/^(\d+)x\s+(.+)$/);
      if (m) return { __stack: true, id: m[2], count: +m[1] };
      return { __stack: true, id: x, count: count || 1 };
    }
    return x;
  }
  window.Item = { of: (id, count) => stack(id, typeof count === 'number' ? count : 1), empty: { __stack: true, id: 'minecraft:air', count: 0 } };
  window.Ingredient = { of: (x) => x };
  window.Fluid = { of: (id, amount) => ({ fluid: id, amount: amount || 1000 }) };
  window.Platform = { isLoaded: (m) => LOADED.has(m) };
  window.global = window.global || {};
  window.Utils = { id: (x) => x };

  function ing(x) {
    if (x == null) return null;
    if (Array.isArray(x)) return x.map(ing);
    if (x.__stack) return x.count > 1 ? { item: x.id, count: x.count } : { item: x.id };
    if (typeof x === 'string') {
      let m = x.match(/^(\d+)x\s+(.+)$/);
      let c = 1; if (m) { c = +m[1]; x = m[2]; }
      let o = x.startsWith('#') ? { tag: x.slice(1) } : { item: x };
      if (c > 1) o.count = c;
      return o;
    }
    return x;
  }
  function res(x) { const s = stack(x); return s && s.__stack ? { id: s.id, count: s.count } : x; }

  function rec(json) {
    const r = { json, id: null };
    OUT.recipes.push(r);
    const h = {
      get(t, p) {
        if (p === 'id') return (id) => { r.id = id; return proxy; };
        return () => proxy;
      }
    };
    const proxy = new Proxy({}, h);
    return proxy;
  }

  function recipeEvent() {
    return {
      shaped(out, pattern, key) {
        const k = {}; for (const c in key) k[c] = ing(key[c]);
        return rec({ type: 'minecraft:crafting_shaped', pattern, key: k, result: res(out) });
      },
      shapeless(out, ings) { return rec({ type: 'minecraft:crafting_shapeless', ingredients: ings.map(ing), result: res(out) }); },
      smelting(out, i) { return rec({ type: 'minecraft:smelting', ingredient: ing(i), result: res(out) }); },
      blasting(out, i) { return rec({ type: 'minecraft:blasting', ingredient: ing(i), result: res(out) }); },
      smoking(out, i) { return rec({ type: 'minecraft:smoking', ingredient: ing(i), result: res(out) }); },
      campfireCooking(out, i) { return rec({ type: 'minecraft:campfire_cooking', ingredient: ing(i), result: res(out) }); },
      stonecutting(out, i) { return rec({ type: 'minecraft:stonecutting', ingredient: ing(i), result: res(out) }); },
      smithing(out, t, b, a) { return rec({ type: 'minecraft:smithing_transform', template: ing(t), base: ing(b), addition: ing(a), result: res(out) }); },
      custom(json) { return rec(JSON.parse(JSON.stringify(json))); },
      remove(f) { OUT.removes.push(JSON.parse(JSON.stringify(f))); },
      replaceInput(f, a, b) { OUT.replaceInput.push([f, ing(a), ing(b)]); },
      replaceOutput(f, a, b) { OUT.replaceOutput.push([f, res(a), res(b)]); },
      get recipes() { return new Proxy({}, { get: () => new Proxy(() => rec({ type: 'kubejs:unknown' }), { get: () => () => {} }) }); },
    };
  }
  function tagEvent(kind) {
    return {
      add(tag, v) { OUT.tags.push([kind, 'add', tag, [].concat(v)]); return this; },
      remove(tag, v) { OUT.tags.push([kind, 'remove', tag, [].concat(v)]); return this; },
      removeAll(tag) { OUT.tags.push([kind, 'removeAll', tag, []]); return this; },
      removeAllTagsFrom(...ids) { OUT.tags.push([kind, 'removeAllTagsFrom', null, ids.flat()]); return this; },
      get(tag) { const self = this; return { add: (v) => self.add(tag, v), remove: (v) => self.remove(tag, v), removeAll: () => self.removeAll(tag) }; },
    };
  }
  const handlers = [];
  window.ServerEvents = {
    recipes(cb) { handlers.push(['recipes', cb]); },
    tags(kind, cb) { handlers.push(['tags:' + kind, cb]); },
  };
  const noop = new Proxy({}, { get: () => () => {} });
  window.RecipeViewerEvents = noop; window.StartupEvents = noop; window.ClientEvents = noop;
  window.JEIEvents = noop; window.ItemEvents = noop; window.BlockEvents = noop;

  window.__runKJS = function () {
    // tags first (as in game), then recipes
    for (const [k, cb] of handlers) if (k.startsWith('tags:')) { try { cb(tagEvent(k.slice(5))); } catch (e) { OUT.errors.push(k + ': ' + e); } }
    for (const [k, cb] of handlers) if (k === 'recipes') { try { cb(recipeEvent()); } catch (e) { OUT.errors.push(k + ': ' + e); } }
    return OUT;
  };
})();
