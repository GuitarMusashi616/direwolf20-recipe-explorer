"""Render 32x32 icons for items/fluids/chemicals from the mods' models + textures and pack them
into sprite sheets (icons/sheet_N.png)."""
import glob, hashlib, io, os, re, zipfile, colorsys
from PIL import Image, ImageDraw

T = 32           # tile size
PER_SHEET = 2048  # 64 x 32 tiles -> 2048 x 1024 px
COLS = 64

INST_MODS = None
_zips = {}


def _open(sid, inst):
    if sid in _zips:
        return _zips[sid]
    z = None
    if sid == 'vanilla':
        z = zipfile.ZipFile(os.path.expanduser('~/AppData/Local/.ftba/bin/versions/1.21.1/1.21.1.jar'))
    elif sid == 'neoforge':
        c = sorted(glob.glob(os.path.expanduser('~/AppData/Local/.ftba/bin/libraries/net/neoforged/neoforge/*/neoforge-*-universal.jar')))
        z = zipfile.ZipFile(c[-1])
    elif sid.startswith('kubejs/'):
        z = ('dir', os.path.join(inst, 'kubejs', sid.split('/', 1)[1]))
    else:
        parts = sid.split('!')
        z = zipfile.ZipFile(os.path.join(inst, 'mods', parts[0]))
        for p in parts[1:]:
            z = zipfile.ZipFile(io.BytesIO(z.read(p)))
    _zips[sid] = z
    return z


class Ctx:
    def __init__(self, R, inst):
        self.R, self.inst = R, inst
        self.tex_cache = {}

    def texture(self, name):
        """name like 'ns:block/stone' -> RGBA image (square, first frame) or None"""
        if not name or name.startswith('#'):
            return None
        if ':' not in name:
            name = 'minecraft:' + name
        if name in self.tex_cache:
            return self.tex_cache[name]
        img = None
        ent = self.R['textures'].get(name)
        if ent:
            si, member = ent
            sid = self.R['source_ids'][si]
            try:
                z = _open(sid, self.inst)
                if isinstance(z, tuple):
                    data = open(os.path.join(z[1], member.split('/', 1)[1]), 'rb').read()
                else:
                    data = z.read(member)
                img = Image.open(io.BytesIO(data)).convert('RGBA')
                w, h = img.size
                if h > w and h % w == 0:
                    img = img.crop((0, 0, w, w))
                elif h != w:
                    img = img.crop((0, 0, min(w, h), min(w, h)))
            except Exception:
                img = None
        self.tex_cache[name] = img
        return img


def norm_model(n):
    if ':' not in n:
        n = 'minecraft:' + n
    return n


def resolve(R, name, depth=0):
    """Returns dict(textures, elements, kind) walking the parent chain."""
    textures, elements, kind, chain = {}, None, None, []
    cur = norm_model(name)
    for _ in range(25):
        chain.append(cur)
        if cur in ('minecraft:builtin/generated', 'minecraft:item/generated'):
            kind = kind or 'generated'
            if cur == 'minecraft:builtin/generated':
                break
        if cur == 'minecraft:builtin/entity':
            kind = kind or 'entity'
            break
        m = R['models'].get(cur)
        if m is None:
            break
        for k, v in (m.get('textures') or {}).items():
            if k not in textures and isinstance(v, str):
                textures[k] = v
        if elements is None and isinstance(m.get('elements'), list):
            elements = m['elements']
        if m.get('loader') and not kind:
            ld = m['loader']
            if 'composite' in ld and isinstance(m.get('children'), dict):
                for ch in m['children'].values():
                    if isinstance(ch, dict) and isinstance(ch.get('parent'), str):
                        sub = resolve(R, ch['parent'], depth + 1)
                        for k, v in sub['textures'].items():
                            textures.setdefault(k, v)
                        if elements is None:
                            elements = sub['elements']
                        kind = sub['kind']
                        break
            elif 'fluid_container' in ld:
                kind = 'bucket'
            elif 'item_layers' in ld:
                kind = 'generated'
        p = m.get('parent')
        if not isinstance(p, str):
            break
        cur = norm_model(p)
    if kind is None:
        kind = 'block' if elements else ('generated' if any(k.startswith('layer') for k in textures) else 'unknown')
    return dict(textures=textures, elements=elements, kind=kind)


def ref(textures, key, depth=0):
    v = textures.get(key.lstrip('#'))
    while isinstance(v, str) and v.startswith('#') and depth < 10:
        v = textures.get(v[1:])
        depth += 1
    return v


def is_grey(img):
    px = img.resize((8, 8)).getdata()
    sat = [colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[1] for r, g, b, a in px if a > 20]
    return bool(sat) and sum(sat) / len(sat) < 0.12


def tint(img, rgb):
    r, g, b, a = img.split()
    r = r.point(lambda v: v * rgb[0] // 255)
    g = g.point(lambda v: v * rgb[1] // 255)
    b = b.point(lambda v: v * rgb[2] // 255)
    return Image.merge('RGBA', (r, g, b, a))


def shade(img, f):
    if f >= 1:
        return img
    return tint(img, (int(255 * f),) * 3)


K = 0.94
OFF = (T - T * K) / 2


def scr(x, y, z):
    sx = (x + z) * (T / 32)
    sy = ((16 - y) + 0.5 * (x - z + 16)) * (T / 32)
    return (OFF + sx * K, OFF + sy * K)


def draw_face(canvas, tex, A, B, C, uv, light):
    tw, th = tex.size
    u0, v0, u1, v1 = [c * tw / 16 for c in uv]
    m00, m01 = B[0] - A[0], C[0] - A[0]
    m10, m11 = B[1] - A[1], C[1] - A[1]
    det = m00 * m11 - m01 * m10
    if abs(det) < 1e-6:
        return
    i00, i01, i10, i11 = m11 / det, -m01 / det, -m10 / det, m00 / det
    dU, dV = (u1 - u0), (v1 - v0)
    a, b = dU * i00, dU * i01
    c = u0 - a * A[0] - b * A[1]
    d, e = dV * i10, dV * i11
    f = v0 - d * A[0] - e * A[1]
    face = tex.transform((T, T), Image.AFFINE, (a, b, c, d, e, f), resample=Image.NEAREST)
    face = shade(face, light)
    mask = Image.new('L', (T, T), 0)
    D = (B[0] + C[0] - A[0], B[1] + C[1] - A[1])
    ImageDraw.Draw(mask).polygon([A, B, D, C], fill=255)
    alpha = face.getchannel('A')
    from PIL import ImageChops
    m = ImageChops.multiply(alpha, mask)
    canvas.paste(face, (0, 0), m)


def render_block(ctx, model, tint_rgb=None):
    tex = model['textures']
    els = model['elements'] or []
    canvas = Image.new('RGBA', (T, T), (0, 0, 0, 0))
    good = 0
    def key(el):
        f, t = el.get('from', [0, 0, 0]), el.get('to', [16, 16, 16])
        return (f[0] + t[0]) / 2 - (f[2] + t[2]) / 2 + (f[1] + t[1]) / 2
    for el in sorted([e for e in els if isinstance(e, dict)], key=key)[:64]:
        try:
            x0, y0, z0 = el['from']
            x1, y1, z1 = el['to']
        except Exception:
            continue
        faces = el.get('faces') or {}
        spec = [
            ('up', (x0, y1, z0), (x1, y1, z0), (x0, y1, z1), [x0, z0, x1, z1], 1.0),
            ('north', (x1, y1, z0), (x0, y1, z0), (x1, y0, z0), [16 - x1, 16 - y1, 16 - x0, 16 - y0], 0.8),
            ('east', (x1, y1, z1), (x1, y1, z0), (x1, y0, z1), [16 - z1, 16 - y1, 16 - z0, 16 - y0], 0.62),
        ]
        for fname, A, B, C, duv, light in spec:
            fc = faces.get(fname)
            if not isinstance(fc, dict):
                continue
            tname = ref(tex, fc.get('texture', ''))
            t = ctx.texture(tname)
            if t is None:
                continue
            if fc.get('tintindex') is not None and is_grey(t):
                t = tint(t, tint_rgb or (0x5c, 0xb3, 0x3c))
            uv = fc.get('uv') if isinstance(fc.get('uv'), list) and len(fc['uv']) == 4 else duv
            draw_face(canvas, t, scr(*A), scr(*B), scr(*C), uv, light)
            good += 1
    return canvas if good else None


def flat(img):
    if img.size[0] != T:
        img = img.resize((T, T), Image.NEAREST if img.size[0] < T else Image.LANCZOS)
    return img


def render_generated(ctx, model):
    tex = model['textures']
    layers = sorted([k for k in tex if re.fullmatch(r'layer\d+', k)], key=lambda k: int(k[5:]))
    canvas = None
    for k in layers:
        t = ctx.texture(ref(tex, k))
        if t is None:
            continue
        t = flat(t)
        if canvas is None:
            canvas = Image.new('RGBA', (T, T), (0, 0, 0, 0))
        canvas.alpha_composite(t)
    return canvas


def render_model(ctx, name, tint_rgb=None):
    if name not in ctx.R['models']:
        return None
    m = resolve(ctx.R, name)
    if m['kind'] == 'generated':
        img = render_generated(ctx, m)
        if img is not None:
            return img
    if m['kind'] == 'bucket':
        tex = m['textures']
        canvas = None
        for k in ('base', 'fluid', 'cover'):
            t = ctx.texture(ref(tex, k))
            if t is not None and k != 'fluid':
                canvas = canvas or Image.new('RGBA', (T, T), (0, 0, 0, 0))
                canvas.alpha_composite(flat(t))
        if canvas is not None:
            return canvas
        t = ctx.texture('minecraft:item/bucket')
        return flat(t) if t else None
    if m['elements']:
        img = render_block(ctx, m, tint_rgb)
        if img is not None:
            return img
    for k in ('layer0', 'particle', 'all', 'side', 'texture', 'front', 'top'):
        t = ctx.texture(ref(m['textures'], k))
        if t is not None:
            return flat(t)
    return None


def blockstate_model(R, ident):
    bs = R['blockstates'].get(ident)
    if not isinstance(bs, dict):
        return None
    v = bs.get('variants')
    if isinstance(v, dict) and v:
        first = v.get('') or v.get('normal') or next(iter(v.values()))
        if isinstance(first, list):
            first = first[0] if first else None
        if isinstance(first, dict) and isinstance(first.get('model'), str):
            return norm_model(first['model'])
    mp = bs.get('multipart')
    if isinstance(mp, list):
        for part in mp:
            ap = part.get('apply') if isinstance(part, dict) else None
            if isinstance(ap, list):
                ap = ap[0] if ap else None
            if isinstance(ap, dict) and isinstance(ap.get('model'), str):
                return norm_model(ap['model'])
    return None


def hue_color(s):
    h = int(hashlib.md5(s.encode()).hexdigest()[:4], 16) / 65535
    r, g, b = colorsys.hsv_to_rgb(h, 0.55, 0.95)
    return (int(r * 255), int(g * 255), int(b * 255))


FLUID_COLORS = {'minecraft:water': (0x3f, 0x76, 0xe4), 'minecraft:flowing_water': (0x3f, 0x76, 0xe4)}


def render_fluid(ctx, ident):
    ns, path = ident.split(':', 1)
    base = re.sub(r'^(still_|flowing_|source_)|(_still|_flowing|_source)$', '', path)
    cands = [f'{ns}:block/{base}_still', f'{ns}:block/fluid/{base}_still', f'{ns}:fluid/{base}_still',
             f'{ns}:block/fluids/{base}_still', f'{ns}:block/fluid/{base}', f'{ns}:fluid/{base}',
             f'{ns}:block/{base}', f'{ns}:block/liquid/{base}_still', f'{ns}:liquid/{base}_still',
             f'{ns}:block/fluid/{base}/still', f'{ns}:fluid/{base}/still', f'{ns}:block/{base}/still']
    t = None
    for c in cands:
        t = ctx.texture(c)
        if t is not None:
            break
    if t is None:  # search texture index for anything named like the fluid
        rx = re.compile(r'^%s:.*(fluid|liquid|block).*/%s(_still)?$' % (re.escape(ns), re.escape(base)))
        for k in ctx.R['textures']:
            if rx.match(k):
                t = ctx.texture(k)
                break
    if t is None:
        t = ctx.texture('minecraft:block/water_still')
        if t is None:
            return None
        t = tint(t, hue_color(ident))
    elif ident in FLUID_COLORS or (is_grey(t)):
        t = tint(t, FLUID_COLORS.get(ident, hue_color(ident)))
    return flat(t)


def render_chem(ctx, ident):
    t = ctx.texture('mekanism:liquid/liquid') or ctx.texture('minecraft:block/water_still')
    if t is None:
        return None
    t = tint(Image.merge('RGBA', (*[t.convert('L')] * 3, t.getchannel('A'))), hue_color(ident))
    img = Image.new('RGBA', (T, T), (0, 0, 0, 0))
    small = t.resize((24, 24), Image.NEAREST)
    m = Image.new('L', (24, 24), 0)
    ImageDraw.Draw(m).ellipse((0, 0, 23, 23), fill=255)
    img.paste(small, (4, 4), m)
    return img


def render_item(ctx, ident):
    ns, path = ident.split(':', 1)
    img = render_model(ctx, f'{ns}:item/{path}')
    if img is None:
        bm = blockstate_model(ctx.R, ident)
        if bm:
            img = render_model(ctx, bm)
    if img is None:
        img = render_model(ctx, f'{ns}:block/{path}')
    if img is None:
        for c in (f'{ns}:item/{path}', f'{ns}:block/{path}', f'{ns}:item/{path.split("/")[-1]}'):
            t = ctx.texture(c)
            if t is not None:
                img = flat(t)
                break
    return img


def render_icons(R, items, site_dir):
    inst = os.path.abspath(os.path.join(site_dir, '..'))
    ctx = Ctx(R, inst)
    out_dir = os.path.join(site_dir, 'icons')
    os.makedirs(out_dir, exist_ok=True)
    for f in glob.glob(os.path.join(out_dir, 'sheet_*.png')):
        os.remove(f)
    tiles, seen, icons = [], {}, []
    fails = 0
    for n, key in enumerate(items):
        try:
            if key.startswith('~f:'):
                img = render_fluid(ctx, key[3:])
            elif key.startswith('~c:'):
                img = render_chem(ctx, key[3:])
            else:
                img = render_item(ctx, key)
        except Exception as e:
            img = None
        if img is None or img.getbbox() is None:
            icons.append(-1)
            fails += 1
            continue
        b = img.tobytes()
        h = hashlib.md5(b).digest()
        if h not in seen:
            seen[h] = len(tiles)
            tiles.append(img)
        icons.append(seen[h])
        if n % 2000 == 0:
            print('  icons', n, '/', len(items))
    sheets = (len(tiles) + PER_SHEET - 1) // PER_SHEET
    for s in range(sheets):
        chunk = tiles[s * PER_SHEET:(s + 1) * PER_SHEET]
        rows = (len(chunk) + COLS - 1) // COLS
        sheet = Image.new('RGBA', (COLS * T, rows * T), (0, 0, 0, 0))
        for i, t in enumerate(chunk):
            sheet.paste(t, ((i % COLS) * T, (i // COLS) * T))
        sheet.save(os.path.join(out_dir, 'sheet_%d.png' % s), optimize=True)
    print('icons: %d tiles, %d sheets, %d without icon' % (len(tiles), sheets, fails))
    return icons, {'tile': T, 'cols': COLS, 'per': PER_SHEET, 'sheets': sheets}
