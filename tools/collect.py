"""Stage 1: read every mod jar (plus nested jars, vanilla and kubejs data) and cache
recipes, tags, lang, models, mod metadata and a texture index to build/raw.pickle.

Usage: python collect.py <instance_dir>
"""
import glob, io, json, os, pickle, re, sys, zipfile

INST = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, '..', 'build')
os.makedirs(BUILD, exist_ok=True)
VANILLA = os.path.expanduser('~/AppData/Local/.ftba/bin/versions/1.21.1/1.21.1.jar')


def loads(b):
    try:
        return json.loads(b.decode('utf-8-sig'))
    except Exception:
        try:  # some mods ship json with comments / trailing commas
            s = re.sub(r'(?m)^\s*//.*$', '', b.decode('utf-8-sig', 'replace'))
            s = re.sub(r',(\s*[}\]])', r'\1', s)
            return json.loads(s)
        except Exception:
            return None


class Src:
    """A jar (possibly nested) or a directory, addressed by an id for later re-reading."""
    def __init__(self, sid, names, reader):
        self.sid, self.names, self.read = sid, names, reader


def jar_sources(path, sid, data=None):
    try:
        z = zipfile.ZipFile(io.BytesIO(data) if data else path)
    except Exception:
        return []
    out = [Src(sid, z.namelist(), z.read)]
    for n in z.namelist():
        if n.startswith('META-INF/jarjar/') and n.endswith('.jar'):
            try:
                out += jar_sources(None, sid + '!' + n, z.read(n))
            except Exception:
                pass
    return out


def dir_source(root, sid, prefix):
    names = []
    for p in glob.glob(os.path.join(root, '**', '*'), recursive=True):
        if os.path.isfile(p):
            names.append(prefix + os.path.relpath(p, root).replace('\\', '/'))
    def rd(n):
        return open(os.path.join(root, n[len(prefix):]), 'rb').read()
    return Src(sid, names, rd)


sources = jar_sources(VANILLA, 'vanilla')
NEO = glob.glob(os.path.expanduser('~/AppData/Local/.ftba/bin/libraries/net/neoforged/neoforge/*/neoforge-*-universal.jar'))
inst_json = json.load(open(os.path.join(INST, 'instance.json')))
neo_ver = inst_json.get('modLoader', '').replace('neoforge-', '')
NEO = [j for j in NEO if neo_ver and neo_ver in j] or NEO[-1:]
for j in NEO:
    sources += jar_sources(j, 'neoforge')
for j in sorted(glob.glob(os.path.join(INST, 'mods', '*.jar'))):
    sources += jar_sources(j, os.path.basename(j))
for sub in ('data', 'assets'):
    d = os.path.join(INST, 'kubejs', sub)
    if os.path.isdir(d):
        sources.append(dir_source(d, 'kubejs/' + sub, sub + '/'))

recipes = {}          # id -> (json, source)
tags = {}             # (kind, tag) -> list of (replace, values)
lang = {}
models = {}           # 'ns:path' (path incl. item/ or block/) -> json
blockstates = {}
textures = {}         # 'ns:path' -> (source index, member name)
mcmeta = {}
mods = {}             # modId -> display name
mod_of_jar = {}       # sid -> [modIds]

for si, s in enumerate(sources):
    for n in s.names:
        if n.endswith('/'):
            continue
        p = n.split('/')
        if n == 'META-INF/neoforge.mods.toml':
            t = s.read(n).decode('utf8', 'replace')
            for block in re.split(r'\[\[\s*mods\s*\]\]', t)[1:]:
                m = re.search(r'modId\s*=\s*"([^"]+)"', block)
                dn = re.search(r'displayName\s*=\s*"([^"]+)"', block)
                if m:
                    mods[m.group(1)] = dn.group(1) if dn else m.group(1)
                    mod_of_jar.setdefault(s.sid, []).append(m.group(1))
            continue
        if len(p) < 4:
            continue
        top, ns, kind = p[0], p[1], p[2]
        if top == 'data':
            if kind in ('recipe', 'recipes') and n.endswith('.json'):
                d = loads(s.read(n))
                if d is not None:
                    rid = ns + ':' + '/'.join(p[3:])[:-5]
                    recipes[rid] = (d, si)
            elif kind == 'tags' and n.endswith('.json') and len(p) >= 5:
                tk = p[3]
                tk = {'items': 'item', 'blocks': 'block', 'fluids': 'fluid'}.get(tk, tk)
                if tk in ('item', 'fluid', 'block') or tk.startswith('mekanism') or tk == 'chemical':
                    d = loads(s.read(n))
                    if isinstance(d, dict):
                        rest = p[5:] if tk == 'mekanism' and len(p) > 5 else p[4:]
                        tag = ns + ':' + '/'.join(rest)[:-5]
                        tags.setdefault((tk if tk in ('item', 'fluid', 'block') else 'chemical', tag), []).append(
                            (bool(d.get('replace')), d.get('values', [])))
        elif top == 'assets':
            if kind == 'lang' and p[3] == 'en_us.json':
                d = loads(s.read(n))
                if isinstance(d, dict):
                    lang.update({k: v for k, v in d.items() if isinstance(v, str)})
            elif kind == 'models' and n.endswith('.json'):
                d = loads(s.read(n))
                if isinstance(d, dict):
                    models[ns + ':' + '/'.join(p[3:])[:-5]] = d
            elif kind == 'blockstates' and n.endswith('.json'):
                d = loads(s.read(n))
                if isinstance(d, dict):
                    blockstates[ns + ':' + '/'.join(p[3:])[:-5]] = d
            elif kind == 'textures':
                if n.endswith('.png'):
                    textures[ns + ':' + '/'.join(p[3:])[:-4]] = (si, n)
                elif n.endswith('.png.mcmeta'):
                    mcmeta[ns + ':' + '/'.join(p[3:])[:-11]] = True

print('sources', len(sources), 'recipes', len(recipes), 'tags', len(tags), 'lang', len(lang),
      'models', len(models), 'textures', len(textures), 'mods', len(mods))
pickle.dump(dict(recipes=recipes, tags=tags, lang=lang, models=models, blockstates=blockstates,
                 textures=textures, mcmeta=mcmeta, mods=mods,
                 source_ids=[s.sid for s in sources]),
            open(os.path.join(BUILD, 'raw.pickle'), 'wb'))
