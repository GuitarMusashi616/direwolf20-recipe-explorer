"""Stage 3: index items, assign catalysts, compute crafting depth, render icons, write site data.

Usage: python build.py [--no-icons]
"""
import json, math, os, pickle, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from catalysts import guess, type_name  # noqa

BUILD = os.path.join(HERE, '..', 'build')
SITE = os.path.join(HERE, '..')
R = pickle.load(open(os.path.join(BUILD, 'raw.pickle'), 'rb'))
N = pickle.load(open(os.path.join(BUILD, 'norm.pickle'), 'rb'))
lang, mods = R['lang'], R['mods']
recipes = N['recipes']
known_items = N['known_items']
block_ids = {k.split('.', 2)[1] + ':' + k.split('.', 2)[2] for k in lang if k.startswith('block.') and k.count('.') == 2}
catalyst_ok = known_items | block_ids

# ---------------------------------------------------------------- items
item_index, items = {}, []


def iid(key):
    i = item_index.get(key)
    if i is None:
        i = item_index[key] = len(items)
        items.append(key)
    return i


def split_key(key):
    if key.startswith('~'):
        k, rest = key[1], key[3:]
    else:
        k, rest = 'i', key
    ns, path = rest.split(':', 1) if ':' in rest else ('minecraft', rest)
    return k, ns, path


def title(path):
    return path.split('/')[-1].replace('_', ' ').title()


def name_of(key):
    k, ns, path = split_key(key)
    if k == 'i':
        for c in ('item.%s.%s', 'block.%s.%s'):
            v = lang.get(c % (ns, path.replace('/', '.')))
            if v:
                return v
    elif k == 'f':
        p2 = re.sub(r'^(still_|flowing_|source_)|(_still|_flowing|_source)$', '', path)
        for c in ('fluid_type.%s.%s', 'fluid.%s.%s', 'block.%s.%s', 'chemical.%s.%s'):
            for p in (path, p2):
                v = lang.get(c % (ns, p))
                if v:
                    return v
        return title(p2)
    else:
        for c in ('chemical.%s.%s', 'gas.%s.%s', 'infuse_type.%s.%s', 'pigment.%s.%s', 'slurry.%s.%s'):
            v = lang.get(c % (ns, path))
            if v:
                return v
    return title(path)


# strip formatting codes from names
def clean(s, key=''):
    s = re.sub(r'§.', '', s)
    if '%' in s:   # names filled in by code at runtime, e.g. "%s Barrel"
        s = title(split_key(key)[2]) if key else s.replace('%s', '').strip()
    return s


# ---------------------------------------------------------------- catalysts per type
items_by_ns = defaultdict(list)
for it in sorted(known_items):
    items_by_ns[it.split(':', 1)[0]].append(it)
type_list = sorted({p['type'] for p in recipes.values()})
type_idx = {t: i for i, t in enumerate(type_list)}
type_cats, missing = {}, []
for t in type_list:
    cats = [c for c in guess(t, items_by_ns, lang) if c]
    ok = [c for c in cats if c in catalyst_ok]
    if cats and not ok:
        missing.append((t, cats))
    type_cats[t] = ok
with open(os.path.join(BUILD, 'catalysts.txt'), 'w', encoding='utf8') as fh:
    for t in type_list:
        fh.write('%s -> %s\n' % (t, type_cats[t]))
    for t, c in missing:
        fh.write('MISSING %s %s\n' % (t, c))

# ---------------------------------------------------------------- recipe table
rec_ids = sorted(recipes)
NO_DEPTH_TYPES = re.compile(r'market|loot|miner|breeding|taming|transformation|temper|trusting|spawner|disassembly|'
                            r'uncrafting|laser_drill|extractor|deep_drill|ability|module_status|'
                            r'heat_properties|augment_data|sacrifice|crop|tree_pollination|goospread|fluiddrop|'
                            r'stonework_generate|ore_tap|atmospheric|accumulat|amadron|spirit_trade|scry|summon|'
                            r'architects_cutter|frame$|rotate_shape|recolou?r|painting|pigment|dye|tap_extract|'
                            r'bee_conversion|alakarkinos|budding_conversion|caster_tome|weather|fire_crafting')


def is_reverse(p):
    """Recipes that turn a compressed thing back (block -> 9 ingots) shouldn't define depth."""
    return False


out_recipes = []
producers = defaultdict(list)   # item idx -> recipe idx
for ri, rid in enumerate(rec_ids):
    p = recipes[rid]
    ins = []
    for s in p['inputs']:
        if s is None:
            ins.append(None)
            continue
        alts = [iid(a) for a in s['alts']]
        ent = [alts[0] if len(alts) == 1 else alts, s['count']]
        if s['tag']:
            ent.append(s['tag'])
        ins.append(ent)
    outs = []
    for s in p['outputs']:
        if not s['alts']:
            continue
        o = [iid(s['alts'][0]), s['count']]
        if s['chance'] is not None and s['chance'] < 1:
            o.append(round(s['chance'], 4))
        outs.append(o)
    rec = [rid, type_idx[p['type']], ins, outs]
    if p['grid']:
        rec.append(p['grid'][0])
    else:
        rec.append(0)
    rec.append(' · '.join(p['info'])[:200])
    out_recipes.append(rec)
for t, cats in type_cats.items():
    for c in cats:
        iid(c)

# ---------------------------------------------------------------- depth / difficulty
NI = len(items)
INF = 10 ** 9
# naturally obtained things count as raw materials (depth 0) even if some recipe can also make them
NATURAL_TAGS = ['c:ores', 'c:raw_materials', 'c:dusts/redstone', 'c:dusts/glowstone', 'minecraft:logs', 'c:cobblestones',
                'c:stones', 'c:sands', 'c:gravels', 'c:crops', 'c:seeds', 'c:strings', 'c:leathers', 'c:bones',
                'c:slime_balls', 'c:ender_pearls', 'c:rods/blaze', 'c:rods/breeze', 'c:gunpowders', 'minecraft:coals', 'c:obsidians',
                'c:eggs', 'c:feathers', 'c:mushrooms', 'minecraft:flowers', 'minecraft:saplings', 'minecraft:leaves',
                'c:netherracks', 'c:end_stones', 'minecraft:dirt', 'c:gems/diamond', 'c:gems/emerald', 'c:gems/lapis',
                'c:gems/quartz', 'c:gems/amethyst', 'c:gems/prismarine', 'c:dusts/salt',
                'c:gems/fluorite', 'c:gems/xychorium', 'c:gems/ender', 'c:geodes', 'c:clusters']
NATURAL_ITEMS = '''clay_ball flint sugar_cane bamboo cactus kelp honeycomb ink_sac glow_ink_sac ghast_tear phantom_membrane
rabbit_hide rabbit_foot nether_wart chorus_fruit prismarine_shard prismarine_crystals nautilus_shell snowball ice
glowstone_dust redstone amethyst_shard quartz coal apple egg milk_bucket wheat ancient_debris shulker_shell echo_shard
sculk blaze_rod breeze_rod ender_pearl slime_ball spider_eye rotten_flesh string bone gunpowder leather feather
cobblestone cobbled_deepslate stone deepslate dirt grass_block sand red_sand gravel clay netherrack end_stone obsidian
soul_sand soul_soil basalt blackstone tuff calcite dripstone_block pointed_dripstone moss_block snow_block packed_ice
sweet_berries glow_berries cocoa_beans carrot potato beetroot melon_slice pumpkin sugar_cane vine lily_pad
heart_of_the_sea nether_star dragon_egg dragon_breath totem_of_undying wither_skeleton_skull trident
water_bucket lava_bucket bucket pufferfish cod salmon tropical_fish beef porkchop chicken mutton rabbit
white_wool magma_block crying_obsidian'''.split()
natural = set()
for t in NATURAL_TAGS:
    for k, v in N['item_tags'].items():
        if k == t or k.startswith(t + '/'):
            natural.update(v)
natural.update('minecraft:' + x for x in NATURAL_ITEMS)
natural.update(['ae2:certus_quartz_crystal', 'ae2:sky_stone_block', '~f:minecraft:water', '~f:minecraft:lava', '~f:minecraft:milk', '~f:neoforge:milk'])
NAT = [items[i] in natural for i in range(len(items))]

usable = []   # recipes that count for depth
for ri, rec in enumerate(out_recipes):
    t = type_list[rec[1]]
    ins = [s for s in rec[2] if s]
    if not rec[3] or not ins or NO_DEPTH_TYPES.search(t.split(':', 1)[1]):
        continue
    usable.append(ri)
    for o in rec[3]:
        if not (len(o) > 2 and o[2] < 0.5):   # ignore unlikely byproducts
            producers[o[0]].append(ri)


def slot_alts(s):
    return s[0] if isinstance(s[0], list) else [s[0]]


def item_ns(i):
    return split_key(items[i])[1]


def slot_val(alts, d, ns, same_mod, ignore=None):
    best = INF
    for a in alts:
        if same_mod and item_ns(a) != ns:
            v = 0
        elif ignore is not None and a in ignore:
            v = 0
        else:
            v = d[a]
        if v < best:
            best = v
    return 0 if best == INF and not alts else best


OUT_NS = {}
for ri in usable:
    OUT_NS[ri] = item_ns(out_recipes[ri][3][0][0])


def good_outs(rec):
    return [o[0] for o in rec[3] if not (len(o) > 2 and o[2] < 0.5)]


def relax(d, same_mod):
    changed = True
    it = 0
    while changed and it < 300:
        changed = False
        it += 1
        for ri in usable:
            rec = out_recipes[ri]
            ns = OUT_NS[ri]
            m = 0
            for s in rec[2]:
                if s:
                    v = slot_val(slot_alts(s), d, ns, same_mod)
                    if v > m:
                        m = v
                        if m >= INF:
                            break
            if m >= INF:
                continue
            v = m + 1
            for o in good_outs(rec):
                if NAT[o]:
                    continue
                if v < d[o]:
                    d[o] = v
                    changed = True


def tarjan(nodes, edges):
    index, low, onstack, stack, comps = {}, {}, set(), [], []
    counter = [0]
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(edges.get(root, ())))]
        index[root] = low[root] = counter[0]; counter[0] += 1
        stack.append(root); onstack.add(root)
        while work:
            v, itr = work[-1]
            pushed = False
            for w in itr:
                if w not in index:
                    index[w] = low[w] = counter[0]; counter[0] += 1
                    stack.append(w); onstack.add(w)
                    work.append((w, iter(edges.get(w, ()))))
                    pushed = True
                    break
                elif w in onstack:
                    low[v] = min(low[v], index[w])
            if pushed:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop(); onstack.discard(w); comp.append(w)
                    if w == v:
                        break
                comps.append(comp)
    return comps


def depths(same_mod):
    d = [0 if (not producers.get(i) or NAT[i]) else INF for i in range(NI)]
    for rnd in range(100):
        relax(d, same_mod)
        inf = {i for i in range(NI) if d[i] >= INF}
        if not inf:
            break
        # graph among unresolved items: unresolved input -> unresolved output
        edges = defaultdict(set)
        for ri in usable:
            rec = out_recipes[ri]
            outs = [o for o in good_outs(rec) if o in inf]
            if not outs:
                continue
            ns = OUT_NS[ri]
            for s in rec[2]:
                if not s:
                    continue
                for a in slot_alts(s):
                    if a in inf and (not same_mod or item_ns(a) == ns):
                        for o in outs:
                            edges[a].add(o)
        comps = tarjan(sorted(inf), edges)
        comp_of = {}
        for ci, c in enumerate(comps):
            for x in c:
                comp_of[x] = ci
        has_in = set()
        for a, outs in edges.items():
            for o in outs:
                if comp_of[a] != comp_of[o]:
                    has_in.add(comp_of[o])
        newly = {}
        for ci, c in enumerate(comps):
            if ci in has_in:
                continue
            cs = set(c)
            for x in c:   # cycle roots: evaluate treating in-cycle inputs as free
                best = INF
                for ri in producers.get(x, ()):
                    rec = out_recipes[ri]
                    ns = OUT_NS[ri]
                    m = 0
                    for s in rec[2]:
                        if s:
                            m = max(m, slot_val(slot_alts(s), d, ns, same_mod, cs))
                    best = min(best, m + 1)
                newly[x] = best if best < INF else 1
        if not newly:
            for i in inf:
                d[i] = 1
            break
        for x, v in newly.items():
            d[x] = v
    relax(d, same_mod)
    rd = {}
    for ri, rec in enumerate(out_recipes):
        if not rec[2] or not any(rec[2]):
            continue
        ns = OUT_NS.get(ri) or (item_ns(rec[3][0][0]) if rec[3] else rec[0].split(':')[0])
        m = 0
        for s in rec[2]:
            if s:
                m = max(m, slot_val(slot_alts(s), d, ns, same_mod))
        rd[ri] = m + 1
    return [0 if x >= INF else x for x in d], rd


item_depth, rec_depth = depths(False)
item_sdepth, rec_sdepth = depths(True)

# raw material count (unique leaf items in cheapest tree), approximated via recursive expansion w/ memo
usable_set = set(usable)
for ri, rec in enumerate(out_recipes):
    rec.append(rec_depth.get(ri, 0))
    rec.append(rec_sdepth.get(ri, 0))
    rec.append(1 if ri in usable_set else 0)

# ---------------------------------------------------------------- mods
ns_names = {}
for i, key in enumerate(items):
    ns = split_key(key)[1]
    ns_names[ns] = mods.get(ns) or ns.replace('_', ' ').title()
for rid in rec_ids:
    ns = rid.split(':')[0]
    ns_names.setdefault(ns, mods.get(ns) or ns.replace('_', ' ').title())
ns_names['minecraft'] = 'Minecraft'
ns_names['c'] = 'Common'
mod_list = sorted(ns_names, key=lambda n: ns_names[n].lower())
mod_idx = {n: i for i, n in enumerate(mod_list)}

# ---------------------------------------------------------------- icons
icons = [-1] * NI
atlas_info = None
if '--no-icons' not in sys.argv:
    from icons import render_icons
    icons, atlas_info = render_icons(R, items, SITE)

# ---------------------------------------------------------------- tags table (for tag slot display names)
out = {
    'mods': [[n, ns_names[n]] for n in mod_list],
    'items': [[key, clean(name_of(key), key), mod_idx[split_key(key)[1]], icons[i], item_depth[i], item_sdepth[i], 1 if NAT[i] else 0]
              for i, key in enumerate(items)],
    'types': [[t, type_name(t, lang), [item_index[c] for c in type_cats[t]]] for t in type_list],
    'recipes': out_recipes,
    'atlas': atlas_info,
}
js = 'window.RECIPE_DATA=' + json.dumps(out, separators=(',', ':'), ensure_ascii=False) + ';'
open(os.path.join(SITE, 'data.js'), 'w', encoding='utf8').write(js)
print('items', NI, 'recipes', len(out_recipes), 'types', len(type_list), 'missing catalysts', len(missing),
      'data.js %.1f MB' % (len(js.encode('utf8')) / 1e6))
print('max depth', max(item_depth), 'max same-mod depth', max(item_sdepth))
