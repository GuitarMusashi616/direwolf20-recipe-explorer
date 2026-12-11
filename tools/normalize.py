"""Stage 2: evaluate conditions, apply KubeJS changes, resolve tags and turn every recipe
into a common shape: inputs (slots of alternatives) and outputs (stacks).
Writes build/norm.pickle.
"""
import json, os, pickle, re, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')
R = pickle.load(open(os.path.join(BUILD, 'raw.pickle'), 'rb'))
KJS = json.load(open(os.path.join(BUILD, 'kubejs_out.json'), encoding='utf8'))

lang = R['lang']
LOADED = set(R['mods']) | {'minecraft', 'neoforge', 'c', 'forge', 'kubejs', 'ftb'}

# ---------------------------------------------------------------- known registries
known_items, known_fluids, known_chems = set(), set(), set()
for k in lang:
    p = k.split('.')
    if len(p) == 3:
        ident = p[1] + ':' + p[2]
        if p[0] == 'item':
            known_items.add(ident)
        elif p[0] in ('fluid_type', 'fluid'):
            known_fluids.add(ident)
        elif p[0] in ('chemical', 'gas', 'infuse_type', 'pigment', 'slurry'):
            known_chems.add(ident)
for m in R['models']:
    ns, path = m.split(':', 1)
    if path.startswith('item/'):
        known_items.add(ns + ':' + path[5:])
known_items.discard('minecraft:air')


def ns_loaded(i):
    return i.split(':', 1)[0] in LOADED if ':' in i else False


# ---------------------------------------------------------------- tags
raw_tags = R['tags']
kj_tag_ops = KJS['tags']


def tag_values(kind, tag):
    vals = []
    for replace, v in raw_tags.get((kind, tag), []):
        if replace:
            vals = []
        vals += v
    return vals


tag_cache = {}


def resolve_tag(kind, tag, stack=()):
    key = (kind, tag)
    if key in tag_cache:
        return tag_cache[key]
    if key in stack:
        return []
    out = []
    for e in tag_values(kind, tag):
        if isinstance(e, dict):
            e = e.get('id')
        if not isinstance(e, str):
            continue
        if e.startswith('#'):
            out += resolve_tag(kind, e[1:], stack + (key,))
        elif ns_loaded(e):
            out.append(e)
    seen, res = set(), []
    for e in out:
        if e not in seen:
            seen.add(e)
            res.append(e)
    tag_cache[key] = res
    return res


all_tag_keys = set(raw_tags)
for kind, op, tag, vals in kj_tag_ops:
    if tag:
        all_tag_keys.add((kind, tag))
for k in sorted(all_tag_keys):
    resolve_tag(*k)
# KubeJS tag edits (applied after resolution, good enough for display)
for kind, op, tag, vals in kj_tag_ops:
    if op == 'removeAllTagsFrom':
        for k, lst in tag_cache.items():
            if k[0] == kind:
                tag_cache[k] = [x for x in lst if x not in vals]
        continue
    key = (kind, tag)
    lst = tag_cache.setdefault(key, [])
    for v in vals:
        if not isinstance(v, str):
            continue
        add = resolve_tag(kind, v[1:]) if v.startswith('#') else [v]
        if op == 'add':
            lst += [a for a in add if a not in lst]
        elif op == 'remove':
            tag_cache[key] = lst = [a for a in lst if a not in add]
    if op == 'removeAll':
        tag_cache[key] = []

item_tags = {t: v for (k, t), v in tag_cache.items() if k == 'item'}
fluid_tags = {t: v for (k, t), v in tag_cache.items() if k == 'fluid'}
chem_tags = {t: v for (k, t), v in tag_cache.items() if k == 'chemical'}
for v in item_tags.values():
    known_items.update(v)
for v in fluid_tags.values():
    known_fluids.update(v)


# ---------------------------------------------------------------- conditions
def cond_ok(c):
    if not isinstance(c, dict):
        return True
    t = c.get('type', '')
    if t.endswith('mod_loaded'):
        return c.get('modid') in LOADED
    if t.endswith(':not'):
        return not cond_ok(c.get('value'))
    if t.endswith(':and'):
        return all(cond_ok(x) for x in c.get('values', []))
    if t.endswith(':or'):
        return any(cond_ok(x) for x in c.get('values', []))
    if t.endswith('tag_empty'):
        return not item_tags.get(c.get('tag', ''), [])
    if t.endswith('item_exists'):
        return ns_loaded(c.get('item', ''))
    if t.endswith(':false'):
        return False
    return True


def conditions_ok(d):
    for k in ('neoforge:conditions', 'conditions', 'forge:conditions', 'fabric:load_conditions'):
        cs = d.get(k)
        if isinstance(cs, list) and not all(cond_ok(c) for c in cs):
            return False
        if isinstance(cs, dict) and not cond_ok(cs):
            return False
    return True


# ---------------------------------------------------------------- ingredient parsing
# An entry key: items 'ns:path', fluids '~f:ns:path', chemicals '~c:ns:path'
# A slot: {'alts': [keys], 'count': n, 'tag': '#ns:tag' or None, 'chance': p}
CHEM_HINT = re.compile(r'chemical|gas|infuse|slurry|pigment|infusion')
FLUID_HINT = re.compile(r'fluid')


def mk(key, count=1, tag=None, chance=None):
    return {'alts': [key] if isinstance(key, str) else list(key), 'count': count, 'tag': tag, 'chance': chance}


def num(v, d=1):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else d


def kind_of(ident, ctx, has_amount):
    """Decide whether a bare id is an item, fluid or chemical."""
    if ctx == 'chem' or (ident in known_chems and ident not in known_items):
        return 'c'
    if ctx == 'fluid' or (has_amount and ident not in known_items) or (ident in known_fluids and ident not in known_items):
        if ident in known_chems and ident not in known_fluids:
            return 'c'
        return 'f'
    return 'i'


def key_for(ident, k):
    return ident if k == 'i' else '~' + k + ':' + ident


def tag_slot(tag, ctx, amount_given):
    tag = tag.lstrip('#')
    if ctx == 'chem' or (tag not in item_tags and tag in chem_tags):
        return 'c', chem_tags.get(tag, [])
    if ctx == 'fluid' or (tag not in item_tags and tag in fluid_tags) or (amount_given and tag in fluid_tags):
        return 'f', fluid_tags.get(tag, [])
    return 'i', item_tags.get(tag, [])


def parse_ing(v, ctx='item', plural=False):
    """Returns a list of slots."""
    if v is None:
        return []
    if isinstance(v, str):
        if v.startswith('#'):
            k, lst = tag_slot(v, ctx, False)
            return [mk([key_for(x, k) for x in lst], 1, v)] if lst else [mk([], 1, v)]
        if ':' in v or v in ('stick',):
            ident = v if ':' in v else 'minecraft:' + v
            m = re.match(r'^(\d+)x\s+(.+)$', ident)
            c = 1
            if m:
                c, ident = int(m.group(1)), m.group(2)
            if ident in known_items or ident in known_fluids or ident in known_chems or ctx != 'item':
                k = kind_of(ident, ctx, False)
                return [mk(key_for(ident, k), c)]
        return []
    if isinstance(v, list):
        subs = [parse_ing(x, ctx) for x in v]
        if plural:
            return [s for sub in subs for s in sub]
        # alternatives
        alts, tag, cnt = [], None, 1
        flat = [s for sub in subs for s in sub]
        if len(flat) == 1:
            return flat
        for s in flat:
            alts += [a for a in s['alts'] if a not in alts]
            cnt = s['count']
            tag = tag or s['tag']
        return [mk(alts, cnt, None)] if alts else []
    if not isinstance(v, dict):
        return []
    t = v.get('type', '')
    amount = v.get('amount')
    count = num(v.get('count', v.get('Count', amount if amount is not None else 1)))
    chance = v.get('chance', v.get('probability'))
    lctx = ctx
    if 'fluid' in v or 'fluid_tag' in v or 'fluidTag' in v or 'fluid' in t:
        lctx = 'fluid'
    if any(k in v for k in ('chemical', 'gas', 'infuse_type', 'slurry', 'pigment', 'chemicalType', 'chemical_type')):
        lctx = 'chem'

    def finish(slots):
        for s in slots:
            if count != 1 or s['count'] == 1:
                s['count'] = count if ('count' in v or 'Count' in v or amount is not None) else s['count']
            if isinstance(chance, (int, float)):
                s['chance'] = chance
        return slots

    for k in ('item', 'id', 'fluid', 'chemical', 'gas', 'infuse_type', 'slurry', 'pigment', 'name'):
        ident = v.get(k)
        if isinstance(ident, str) and ident.startswith('#') and k in ('fluid', 'chemical', 'gas', 'item'):
            kind, lst = tag_slot(ident, 'fluid' if k == 'fluid' else ('item' if k == 'item' else 'chem'), True)
            return finish([mk([key_for(x, kind) for x in lst], 1, ident)])
        if isinstance(ident, str) and ':' in ident and not ident.startswith('#'):
            if k == 'name' and ident not in known_items and ident not in known_fluids:
                continue
            kk = kind_of(ident, 'chem' if k in ('chemical', 'gas', 'infuse_type', 'slurry', 'pigment') else ('fluid' if k == 'fluid' else lctx),
                         amount is not None and 'count' not in v)
            return finish([mk(key_for(ident, kk), 1)])
        if isinstance(ident, dict):  # e.g. {"item": {"id": ...}}
            return finish(parse_ing(ident, lctx))
    for k in ('tag', 'fluid_tag', 'fluidTag'):
        tg = v.get(k)
        if isinstance(tg, dict):
            tg = tg.get('tag') or tg.get('id')
        if isinstance(tg, str):
            kind, lst = tag_slot(tg, 'fluid' if k != 'tag' else lctx, amount is not None and 'count' not in v)
            return finish([mk([key_for(x, kind) for x in lst], 1, '#' + tg.lstrip('#'))])
    if t in ('neoforge:compound',) or 'children' in v:
        return finish(parse_ing(v.get('children', v.get('ingredients', [])), lctx))
    if t == 'neoforge:difference' or t == 'neoforge:intersection':
        return finish(parse_ing(v.get('base') or v.get('children', []), lctx))
    if 'items' in v and isinstance(v['items'], (list, str)):
        x = v['items']
        if isinstance(x, str):
            return finish(parse_ing(x, lctx))
        return finish(parse_ing(x, lctx))
    if 'fluids' in v and isinstance(v['fluids'], list):
        return finish(parse_ing(v['fluids'], 'fluid'))
    for k in ('ingredient', 'value', 'values', 'stack', 'base', 'input', 'output', 'result', 'basePredicate', 'item_stack', 'itemStack'):
        if k in v and isinstance(v[k], (dict, list, str)):
            sub = parse_ing(v[k], lctx)
            if sub:
                return finish(sub)
    return []


# ---------------------------------------------------------------- recipe parsing
META = {'type', 'group', 'category', 'conditions', 'neoforge:conditions', 'pattern', 'key', 'show_notification',
        'fabric:load_conditions', 'forge:conditions', 'sequence', 'transitional_item', 'transitionalItem', 'loops',
        'entity', 'entity_type', 'mob', 'ritual_type', 'ritual_dummy', 'activation_item_tooltip', 'command',
        'pentacle_id', 'spirit_job_type', 'biome', 'dimension', 'weather', 'structure', 'tooltip', 'desc',
        'description', 'texture', 'color', 'icon', 'display', 'model', 'name', 'trim_pattern', 'keepNbtOfReagent',
        'keep_components', 'copy_nbt', 'nbt', 'components', 'components_to_copy', 'target_entity', 'adjacent'}
OUT_RE = re.compile(r'(result|output|product|yield|drop|disassembly_items|^out$|^outputs?$|secondary|byproduct|^main_output)', re.I)
NUM_KEYS = re.compile(r'(time|tick|duration|energy|power|cost|experience|xp|^exp$|heat|temperature|mana|source|rf|fe|pressure|progress|amount|chance|loops|stress|speed|level|tier|souls|blood|charge)', re.I)


def nice_num_key(k):
    k = re.sub(r'([a-z])([A-Z])', r'\1 \2', k).replace('_', ' ')
    return k.strip().lower()


def parse_recipe(rid, d):
    t = d.get('type', '')
    if isinstance(t, str) and t and ':' not in t:
        t = 'minecraft:' + t
    inputs, outputs, info = [], [], []
    grid = None
    # shaped style
    if isinstance(d.get('pattern'), list) and isinstance(d.get('key'), dict):
        pat = [r for r in d['pattern'] if isinstance(r, str)]
        w = max((len(r) for r in pat), default=0)
        h = len(pat)
        keyslots = {}
        for ch, val in d['key'].items():
            s = parse_ing(val)
            keyslots[ch] = s[0] if s else None
        for r in pat:
            for i in range(w):
                ch = r[i] if i < len(r) else ' '
                inputs.append(keyslots.get(ch) if ch != ' ' else None)
        grid = (w, h)
    for k, v in d.items():
        if k in META or (grid and k in ('pattern', 'key')):
            continue
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if NUM_KEYS.search(k) and v:
                info.append('%s: %s' % (nice_num_key(k), ('%g' % v)))
            continue
        if isinstance(v, bool):
            continue
        is_out = bool(OUT_RE.search(k))
        ctx = 'chem' if CHEM_HINT.search(k) else ('fluid' if FLUID_HINT.search(k) else 'item')
        plural = k.endswith('s') or (isinstance(v, list) and k not in ('ingredient', 'base', 'addition', 'template', 'catalyst', 'reagent'))
        if k in ('ingredients', 'inputs', 'pedestalItems', 'pedestal_items', 'reagents', 'ingredients_list', 'item_inputs', 'fluid_inputs', 'components'):
            plural = True
        if isinstance(v, dict) and not any(x in v for x in ('item', 'id', 'tag', 'fluid', 'chemical', 'gas', 'items', 'ingredient', 'type', 'children', 'fluid_tag', 'value', 'values', 'stack', 'base')):
            # container of named sub-ingredients (e.g. {"input": .., "catalyst": ..})
            slots = []
            for kk, vv in v.items():
                slots += parse_ing(vv, 'chem' if CHEM_HINT.search(kk) else ('fluid' if FLUID_HINT.search(kk) else ctx), plural=isinstance(vv, list))
        else:
            slots = parse_ing(v, ctx, plural=plural)
        if not slots:
            continue
        if is_out:
            outputs += slots
        else:
            inputs += slots
    seq = d.get('sequence')
    if isinstance(seq, list):  # create sequenced assembly
        steps = []
        for st in seq:
            if not isinstance(st, dict):
                continue
            ings = st.get('ingredients', [])
            for s in parse_ing(ings[1:] if isinstance(ings, list) else [], plural=True):
                inputs.append(s)
            steps.append(str(st.get('type', '?')).split(':')[-1].replace('_', ' '))
        if steps:
            info.append('steps: ' + ' → '.join(steps) + (' ×%d' % d['loops'] if isinstance(d.get('loops'), int) else ''))
    ws = [o['chance'] for o in outputs if isinstance(o.get('chance'), (int, float))]
    if ws and max(ws) > 1:  # weights rather than probabilities
        tot = sum(o['chance'] if isinstance(o.get('chance'), (int, float)) else 1 for o in outputs)
        for o in outputs:
            o['chance'] = (o['chance'] if isinstance(o.get('chance'), (int, float)) else 1) / tot
    if not outputs and t == 'domum_ornamentum:architects_cutter' and isinstance(d.get('block'), str):
        outputs = [mk(d['block'], num(d.get('count')))]
        inputs = []
    return t, inputs, outputs, grid, info


# ---------------------------------------------------------------- gather + KubeJS
recipes = {}
for rid, (d, si) in R['recipes'].items():
    if not isinstance(d, dict) or not conditions_ok(d):
        continue
    recipes[rid] = d
for r in KJS['recipes']:
    rid = r['id'] or ('kubejs:generated/%d' % len(recipes))
    if r['id'] and ':' not in rid:
        rid = 'kubejs:' + rid
    recipes[rid] = r['json']


def filt_match(f, rid, inputs_ids, output_ids, rtype):
    if isinstance(f, str):
        return rid == f
    if isinstance(f, list):
        return any(filt_match(x, rid, inputs_ids, output_ids, rtype) for x in f)
    if not isinstance(f, dict):
        return False
    ok = True
    if 'id' in f:
        ok &= rid == f['id']
    if 'output' in f:
        o = f['output']
        ok &= (o in output_ids) or (isinstance(o, str) and o.startswith('#') and bool(set(item_tags.get(o[1:], [])) & output_ids))
    if 'input' in f:
        o = f['input']
        ok &= (o in inputs_ids) or (isinstance(o, str) and o.startswith('#') and bool(set(item_tags.get(o[1:], [])) & inputs_ids))
    if 'mod' in f:
        ok &= rid.split(':')[0] == f['mod']
    if 'type' in f:
        ok &= rtype == f['type']
    if 'not' in f:
        ok &= not filt_match(f['not'], rid, inputs_ids, output_ids, rtype)
    return ok


parsed = {}
stats = defaultdict(lambda: [0, 0, 0])
for rid, d in recipes.items():
    try:
        t, ins, outs, grid, info = parse_recipe(rid, d)
    except Exception as e:
        print('parse error', rid, e)
        continue
    st = stats[t]
    st[0] += 1
    if not ins:
        st[1] += 1
    if not outs:
        st[2] += 1
    parsed[rid] = dict(type=t, inputs=ins, outputs=outs, grid=grid, info=info)

# removals
removed = 0
for f in KJS['removes']:
    simple_id = f.get('id') if isinstance(f, dict) and set(f) == {'id'} else None
    if simple_id is not None:
        if simple_id in parsed:
            del parsed[simple_id]
            removed += 1
        continue
    for rid in list(parsed):
        p = parsed[rid]
        ins = {a for s in p['inputs'] if s for a in s['alts']}
        outs = {a for s in p['outputs'] for a in s['alts']}
        if filt_match(f, rid, ins, outs, p['type']):
            del parsed[rid]
            removed += 1


def as_slot(x):
    s = parse_ing(x)
    return s[0] if s else None


def same_slot(a, b):
    if a is None or b is None:
        return False
    if a['tag'] and b['tag']:
        return a['tag'] == b['tag']
    return set(a['alts']) == set(b['alts'])


for f, a, b in KJS['replaceInput']:
    sa, sb = as_slot(a), as_slot(b)
    if not sa or not sb:
        continue
    for rid, p in parsed.items():
        if isinstance(f, dict) and 'id' in f and f['id'] != rid:
            continue
        for i, s in enumerate(p['inputs']):
            if s and (same_slot(s, sa) or (len(sa['alts']) == 1 and sa['alts'][0] in s['alts'] and not sa['tag'] and len(s['alts']) == 1)):
                p['inputs'][i] = dict(sb, count=s['count'])
for f, a, b in KJS['replaceOutput']:
    for rid, p in parsed.items():
        if isinstance(f, dict) and 'id' in f and f['id'] != rid:
            continue
        for s in p['outputs']:
            if a.get('id') in s['alts']:
                s['alts'] = [b.get('id')]

print('recipes', len(parsed), 'removed', removed)
with open(os.path.join(BUILD, 'type_stats.txt'), 'w', encoding='utf8') as fh:
    for t, (n, ni, no) in sorted(stats.items(), key=lambda x: -x[1][0]):
        fh.write('%6d %5d %5d %s\n' % (n, ni, no, t))
pickle.dump(dict(recipes=parsed, item_tags=item_tags, fluid_tags=fluid_tags, chem_tags=chem_tags,
                 known_items=known_items, known_fluids=known_fluids, known_chems=known_chems),
            open(os.path.join(BUILD, 'norm.pickle'), 'wb'))
