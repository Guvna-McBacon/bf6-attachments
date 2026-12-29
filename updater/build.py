"""Work out what each Battlefield 6 attachment changes, from BF6 Weapon Analyzer data.

Reads JSON only and never runs code from that project. Called by update.py:
    python build.py <folder holding data/> <output.json>
"""
import json
import math
import sys

R = sys.argv[1]
OUT = sys.argv[2]
J = lambda f: json.load(open(f'{R}/data/{f}.json', encoding='utf-8'))
A, M, B, W, H, BL, T, N = [J(f) for f in ('attachments', 'ammo', 'balance_tables', 'weapons', 'hit_zones',
                                         'ballistics', 'attachment-tooltips', 'attachment-names')]
SL = [('muzzle', 'Muzzle', 'MUZZLES'), ('barrel', 'Barrel', 'BARRELS'), ('grip', 'Underbarrel', 'GRIPS'),
      ('laser', 'Laser', 'LASERS'), ('light', 'Light', 'LIGHTS'), ('mag', 'Magazine', None),
      ('ammo', 'Ammunition', 'AMMO'), ('sight', 'Scope', 'SIGHTS'), ('ergo', 'Ergonomics', 'ERGOS'),
      ('accessory', 'Optic accessory', 'ACCESSORIES')]
LABEL = {s: l for s, l, _ in SL}
CAT = {k: {x['id']: x for x in A[k]} for k in ('MUZZLES', 'BARRELS', 'GRIPS', 'LASERS', 'LIGHTS', 'ERGOS', 'SIGHTS', 'ACCESSORIES')}
CAT['AMMO'] = {x['id']: x for x in M['AMMO']}
CATOF = {s: k for s, _, k in SL}
UT = {'Fire while Sprinting': 'Can fire while sprinting', 'Gadget Draw Speed': 'Faster launcher gadget draw',
      'Auto-Zeroing': 'Automatic scope zeroing', 'Reload in ADS': 'Can reload while aiming',
      'Rechamber in ADS': 'Can work the bolt while aiming'}
IRONS = ('iron', 'carry_handle_irons', 'cqb_sights', 'flip_up_irons')
prob, out = [], []


def f(v, d=0):
    s = f'{v:.{d}f}'
    return s.rstrip('0').rstrip('.') if '.' in s else s


def clamp(i, t):
    return max(0, min(len(t) - 1, i))


def dmg_at(d, r):
    v = d[0]['d']
    for q in d:
        if q['r'] <= r:
            v = q['d']
    return v


def nice(slot, a, wid):
    n = N['byWeapon'].get(wid, {}).get(slot, {}).get(a)
    if n:
        return n
    if slot == 'mag':
        return A['WEAPON_MAG'][wid]['mags'].get(a, {}).get('name') or a
    return CAT[CATOF[slot]].get(a, {}).get('name') or a


for w in W:
    i = w['id']
    wa, wm, wam = A['WEAPON_ATTS'][i], A['WEAPON_MAG'][i], M['WEAPON_AMMO'][i]
    hip, ads = w['recoil']['hip'], w['recoil']['ads']
    defs = {'barrel': wa.get('barrelDef'), 'ammo': wam['def'], 'mag': wm['def']}
    eo = wam.get('effectOverrides') or {}
    po_all = wam.get('projectileOverrides') or {}
    vt = wam.get('velocityTreatments') or {}
    ammo0 = {**CAT['AMMO'][defs['ammo']], **(eo.get(defs['ammo']) or {})}
    dref = ammo0.get('hipSpreadTierMod') or 0
    tab = B['HIP_SPREAD_TABLE']
    hi = B['HIP_SPREAD_BASE_INDEX_OVERRIDES'].get(i, B['HIP_SPREAD_BASE_INDEX'].get(i))
    mult = B['RECOIL_MULT'][i]
    deps = wa.get('dependencies') or []
    bar0 = CAT['BARRELS'].get(defs['barrel']) or {}
    mag0 = wm['mags'][defs['mag']]

    def val(rec, k, d=0):
        m = rec.get(k + 'ByWeapon') or {}
        return m[i] if i in m else rec[k] if rec.get(k) is not None else d

    def stock(k):  # tier steps already on the gun from its default barrel and magazine
        return val(bar0, k) + val(mag0, k)
    if hi is not None:
        dref += val(bar0, 'hipSpreadTierMod')
    rows = []
    for slot, label, cat in SL:
        if slot == 'mag':
            ids = list(wm['mags'])
        elif slot == 'ammo':
            ids = [x['id'] for x in M['AMMO'] if x['id'] in wam['ammo']]
        elif slot == 'ergo':
            ids = (A['WEAPON_ERGO'].get(i) or {}).get('avail', [])
        elif slot == 'accessory':
            ids = (A['WEAPON_ACCESSORY'].get(i) or {}).get('avail', [])
        else:
            ids = wa.get(slot) or []
        for a in ids:
            if a == 'none':
                continue
            if slot == 'mag':
                o = dict(wm['mags'][a])
            elif a in CAT[cat]:
                o = dict(CAT[cat][a])
            else:
                prob.append(f'{i} {slot} {a} missing in catalog')
                continue
            if o.get('legacy'):
                continue
            wo = (o.get('weaponOverrides') or {}).get(i) or {}
            base_pts = o.get('pts')
            if slot in ('grip', 'laser', 'light'):
                o.update((o.get('frostyModifiers') or {}).get(i) or {})
                if wo:
                    prob.append(f'{i} {slot} {a} has mount weaponOverrides {list(wo)}')
            if slot in ('muzzle', 'ergo'):
                o.update(wo)
            if slot == 'ammo':
                o.update(eo.get(a) or {})

            own = bar0 if slot == 'barrel' else mag0 if slot == 'mag' else ammo0 if slot == 'ammo' else {}

            def g(k, d=0):
                x = val(o, k, d)
                if d == 1:  # factor
                    y = val(own, k, 1)
                    return x if x == 0 or y == 0 else x / y
                return x - val(own, k, d)

            add, sub, info = [], [], []

            def put(good, t):
                (add if good else sub).append(t)

            def ratio(lbl, m, low=True):
                p = (m - 1) * 100
                if abs(p) >= .5:
                    put((p < 0) == low, f'{lbl} {"+" if p > 0 else "-"}{f(abs(p))}%')

            def rng(lbl, x, y, u, low, d=0):
                if f(x, d) != f(y, d):
                    put((y < x) == low, f'{lbl} {f(x, d)} to {f(y, d)}{u}')

            semi = (o.get('semiAuto') or {}) if slot == 'ergo' else {}
            # Recoil
            t = g('adsRecoilTierMod') + semi.get('adsRecoilTierMod', 0)
            ht = g('hipRecoilTierMod') + semi.get('hipRecoilTierMod', 0)
            r, hr = mult ** t, (hip.get('amountMult') or mult) ** ht
            ratio('Vertical recoil', r)
            if abs(r - hr) > .01:
                ratio('Hipfire recoil', hr)
            v = g('adsRecoilVariationTierMod')
            if v:
                ratio('Horizontal recoil', ads['dirVarMult'] ** v)
            dm = g('adsRecoilDecayMult', 1) * semi.get('recoilDecreaseFactorMult', 1)
            if o.get('recoilDecreaseFactorOverride') is not None:
                info.append('Recoil recovery works differently with this fitted; no simple figure')
            ratio('Recoil recovery', dm, False)
            if (o.get('recoilDurationOverride') or 0) > ads['duration'] + .01:
                add.append('Smoother kick (less recoil buildup)')
            # Spread
            sm = g('adsSpreadIncMult', 1)
            so = (o.get('adsSpreadDynOverride') or {}).get('inc')
            if so is not None and w.get('recoilIncAds'):
                sm *= so / w['recoilIncAds']
            if semi.get('spreadIncMult') == 0:
                add.append('No accuracy loss per shot')
            elif so is not None and w.get('recoilIncAds', 1) < .01:
                sub.append('Aimed shots lose accuracy with each shot')
            else:
                ratio('Aimed spread per shot', sm)
            hm = g('hipSpreadIncMult', 1)
            hso = (o.get('hipSpreadDynOverride') or {}).get('inc')
            hb = ((w.get('spreadDyn') or {}).get('hip') or {}).get('inc')
            if hso is not None and hb:
                hm *= hso / hb
            ratio('Hipfire spread per shot', hm)
            hs = g('hipSpreadTierMod')
            shift = dref + hs
            if shift != dref or (o.get('deployed') and hi is None):
                if hi is None:
                    prob.append(f'{i} {slot} {a} no hipfire base')
                else:
                    ratio('Hipfire spread', tab[clamp(hi - shift, tab)]['hipStand'] / tab[clamp(hi - dref, tab)]['hipStand'])
            mv = g('movingAdsSpreadTierMod')
            if mv:
                mt = B['MOVING_ACC_TIERS']
                b0 = ((w.get('spread') or {}).get('adsMove') or [None])[0]
                if b0 in mt:
                    k0 = mt.index(b0) + stock('movingAdsSpreadTierMod')
                    ratio('Moving aimed spread', mt[clamp(k0 + mv, mt)] / mt[clamp(k0, mt)])
                else:
                    prob.append(f'{i} {slot} {a} moving spread base {b0}')
            # Handling
            tt = B['ADS_SPD_TIERS']
            ad = g('adsTimeTierMod') - g('adsTimeTierShift')
            if ad:
                k = wm['defAds'] + stock('adsTimeTierMod') - stock('adsTimeTierShift')
                rng('Aim time', tt[clamp(k, tt)], tt[clamp(k + ad, tt)], ' ms', True)
            mt = B['ADS_MOVE_TIERS']
            am = g('adsMoveSpeedTierShift')
            if am:
                k = wm['defAms'] - stock('adsMoveSpeedTierShift')
                ratio('Aimed move speed', mt[clamp(k - am, mt)] / mt[clamp(k, mt)], False)
            sp = g('sprintRecoveryTierShift')
            if sp:
                st = B['DRAW_TIME_TABLES']['sprint']
                k = wm['sprintRecoveryBaseIndex'] - stock('sprintRecoveryTierShift')
                rng('Sprint to fire', st[clamp(k, st)], st[clamp(k - sp, st)], ' ms', True)
            dp = g('deployTimeTierShift')
            if dp:
                dt = B['DRAW_TIME_TABLES'][wm['deployTimeTable']]['deploy']
                k = wm['deployBaseIndex'] - stock('deployTimeTierShift')
                rng('Draw time', dt[clamp(k, dt)], dt[clamp(k - dp, dt)], ' ms', True)
            ratio('Sway', g('weaponSwayMult', 1))
            # Bullet speed
            def vel(ammo):
                q = vt.get(ammo)
                if not q:
                    return w['bulletVel']
                if q.get('kind') == 'subsonic-tier':
                    return w['bulletVel'] * B['VELOCITY_LADDER'] ** q['subsonicVelocityTier']
                return q.get('subsonicVelocityMps') or w['bulletVel']
            bm = lambda rec: B['VELOCITY_LADDER'] ** -rec['velTierMod'] if rec.get('velTierMod') is not None else (rec.get('velMult') or 1)
            bv = nv = vel(defs['ammo']) * bm(bar0)
            if slot == 'barrel':
                nv = vel(defs['ammo']) * bm(o)
            if slot == 'ammo':
                nv = vel(a) * bm(bar0)
            fl = lambda x: math.floor(round(x * 100) / 100)
            rng('Bullet speed', fl(bv), fl(nv), ' m/s', False)
            if slot == 'ammo':
                bw = BL['weapons'].get(i, {})
                dr = lambda z: BL['projectiles'].get(bw.get('ammo', {}).get(z, bw.get('base')), {}).get('dragPerMeter')
                d0, d1 = dr(defs['ammo']), dr(a)
                if d0 is None or d1 is None:
                    prob.append(f'{i} ammo {a} no drag')
                elif d0:
                    ratio('Bullet drag', d1 / d0)
                hz = H['weapons'][i]
                hz = hz.get('ammo', hz)
                h0, h1 = hz.get(defs['ammo']), hz.get(a)
                if not isinstance(h0, dict) or not isinstance(h1, dict):
                    prob.append(f'{i} ammo {a} hit zones {str(H["weapons"][i])[:160]}')
                else:
                    for ks, l in ((('headshot', 'head'), 'Headshot damage'), (('limb',), 'Limb damage')):
                        x = next((h0[k] for k in ks if k in h0), None)
                        y = next((h1[k] for k in ks if k in h1), None)
                        if x is None or y is None:
                            prob.append(f'{i} {a} hit zone keys {list(h0)}')
                        else:
                            rng(l, x, y, 'x', False, 2)
                c = B['COLLATERAL_MULT_OVERRIDE'].get(i, {})
                x, y = c.get(defs['ammo']), c.get(a)
                if x is None or y is None:
                    prob.append(f'{i} ammo {a} no penetration value')
                else:
                    rng('Damage through targets', x, y, 'x', False, 2)
                base = B['HEALTH_REGEN_DELAY_S']
                rng('Enemy healing delay', base + (ammo0.get('healthRegenDelayAddS') or 0), base + (o.get('healthRegenDelayAddS') or 0), ' s', False, 1)
                plain = {'pellets': w.get('pellets', 1), 'dmg': w['dmg']}
                x, y = po_all.get(defs['ammo']) or plain, po_all.get(a) or plain
                if x != y:
                    info.append(f"Pellets {x['pellets']} to {y['pellets']}")
                    for m_ in (5, 10, 17, 30):
                        rng(f'Max damage at {m_} m', dmg_at(x['dmg'], m_) * x['pellets'], dmg_at(y['dmg'], m_) * y['pellets'], '', False)
            # Spotting (ammunition is compared with the default round)
            for key, l, unit in (('worldSpot', 'In-world spotting range when firing', w['worldSpot'] * val(bar0, 'worldSpotMult', 1)),
                                 ('minimapSpot', 'Minimap spotting range when firing', w['minimapSpot'] * val(bar0, 'minimapSpotMult', 1))):
                if unit == 0 or (slot == 'barrel' and defs['barrel'] == a):
                    continue
                m0 = 1
                m1 = g(key + 'Mult', 1)
                if m1 == 0:
                    add.append('Firing does not spot you in-world' if key == 'worldSpot' else 'Firing does not spot you on the minimap')
                elif abs(m1 - m0) > 1e-6:
                    # Weapons whose default round is already quiet store that in the weapon value.
                    rng(l, unit, unit * m1, ' m', True)
            if slot == 'mag':
                m0 = mag0
                rng('Capacity', m0['mag'], o['mag'], ' rounds', False)

                def rl(m):
                    if m.get('tacRldOverrideMs'):
                        return m['tacRldOverrideMs'] / 1000
                    return w['tacRld'] / (B['RELOAD_SPEED_MULTIPLIERS'][m.get('reloadSpeedTier') or 0] * (m.get('reloadSpeedMult') or 1))
                if w.get('tacRld'):
                    rng('Reload', rl(m0), rl(o), ' s', True, 2)
                if o.get('projectileOverride'):
                    for m_ in (5, 50, 100):
                        rng(f'Damage at {m_} m', dmg_at(w['dmg'], m_), dmg_at(o['projectileOverride']['dmg'], m_), '', False)
            elif g('reloadSpeedMult', 1) != 1 and w.get('tacRld'):
                rng('Reload', w['tacRld'], w['tacRld'] / o['reloadSpeedMult'], ' s', True, 2)
            # Yes/no effects
            if o.get('setsFireModeAuto'):
                add.append('Adds full auto')
                if o.get('autoRpm'):
                    rng('Fire rate', w['rpm'], o['autoRpm'], ' rpm', False)
            if o.get('setsFireModeBurst'):
                add.append('Adds burst fire')
            if (o.get('visualRecoil') or 0) < 0:
                add.append('Less visual recoil')
            if o.get('laserVisible') is True:
                sub.append('Laser visible to enemies')
            if o.get('laserVisible') is False:
                info.append('Laser not visible to enemies')
            for k, v_ in (o.get('utilities') or {}).items():
                if k == 'Flashlight':
                    when = {'Toggleable': 'switch on and off', 'ADS': 'on when aiming', 'Hipfire': 'on when hipfiring'}
                    add.append('Light can blind enemies (' + when.get(v_[5:-1], v_) + ')')
                else:
                    add.append(UT.get(k, k))
            if a == 'ag_coating':
                add.append('Less visible scope glint')
            if a == 'canted_irons':
                add.append('Backup iron sights at an angle')
            if a == 'secondary_optic':
                add.append('Second sight or extra magnification')
                info.append('Covers Canted Reflex, Piggyback Reflex, G43 Magnifier and Adjustable Magnification')
            if a == 'match_trigger' and semi:
                info.append('Works only in semi-auto')
            if o.get('deployed'):
                d, m = o['deployed'], []
                m.append(f"vertical recoil {f((mult ** (t + d.get('recoilTierMod', 0)) - 1) * 100)}%")
                if d.get('adsSpreadK', 1) != 1:
                    m.append(f"aimed spread per shot {f((d['adsSpreadK'] - 1) * 100)}%")
                if d.get('hipSpreadTierMod') and hi is not None:
                    q = tab[clamp(hi - dref - hs - d['hipSpreadTierMod'], tab)]['hipStand'] / tab[clamp(hi - dref, tab)]['hipStand']
                    m.append(f'hipfire spread {f((q - 1) * 100)}%')
                add.append('When mounted: ' + ', '.join(m))
            for b in A['GAME_BUGS']:
                if b['slot'] == slot and i in b['weapons'] and a in b['attachments']:
                    info.append('Known game issue: ' + b['note'])
            sps = wa.get('sightPoints') or {}
            pts = wam['ammo'][a] if slot == 'ammo' else sps[a] if slot == 'sight' and sps.get(a) is not None else wo.get('pts', base_pts)
            h = T['byWeapon'].get(i, {}).get(slot, {}).get(a)
            desc = T['descriptions'].get(h, '') if h else ''
            nm = nice(slot, a, i)
            req = []
            for dd in deps:
                if dd['slot'] == slot and dd['attachment'] == a:
                    if slot == 'accessory':
                        info.append('Fits only with certain scopes')
                    else:
                        by = {}
                        for q in dd['requiresAny']:
                            by.setdefault(q['slot'], []).append(nice(q['slot'], q['attachment'], i) if q['attachment'] != 'none' else 'none')
                        req.append(' or '.join(f'{LABEL.get(s, s)}: {", ".join(v)}' for s, v in by.items()))
            if slot == 'sight' and a not in IRONS and o.get('magnification') and ' LPVO' in o['name'] + nm:
                info.append(f"Up to {f(o['magnification'], 1)}x")
            nm = ' '.join(nm.split())
            txt = ' '.join(add + sub)
            for pat, key, say in (('sway', 'weaponSwayMult', 'a sway change'), ('headshot', 'Headshot', 'more headshot damage'),
                                  ('improved penetration', 'through targets', 'more penetration'),
                                  ('movement speed', 'adsMoveSpeedTierShift', 'slower aimed movement'), ('weapon draw speed', 'deployTimeTierShift', 'a draw speed change')):
                there = (val(o, key, 0) not in (0, 1) or (key != 'weaponSwayMult' and val(o, key, 0) != 0)) if key[0].islower() and key != 'through targets' else key in txt
                there = there or (key == 'deployTimeTierShift' and 'Draw time' in txt) or (key == 'adsMoveSpeedTierShift' and 'Aimed move' in txt)
                if i == 'vssm' and key == 'through targets':
                    continue  # its default round already has full penetration
                if pat in desc and not there and a != 'underslung_mount' and defs.get(slot) != a and 'Known game issue' not in ' '.join(info):
                    info.append(f"The game's text promises {say}, but the data " + ('has no value for it' if (i, a) == ('m357trait', 'penetration') else 'shows none'))
            rows.append([label, nm, pts, add, sub, info, desc, 1 if defs.get(slot) == a else 0, req, a])
    # Mounts that take only one part out of several kinds, such as a laser or a light
    rails = [[LABEL[t] for t in m['accepts']] for m in (wa.get('slots') or {}).values() if len(m['accepts']) > 1]
    # Parts that need another part: every rule must hold, and any one listed part satisfies a rule
    needs = {}
    for dd in deps:
        needs.setdefault(f"{LABEL[dd['slot']]}/{dd['attachment']}", []).append(
            [[LABEL[q['slot']], q['attachment']] for q in dd['requiresAny']])
    out.append({'id': i, 'name': w['name'], 'cls': w['cls'], 'rows': rows, 'rails': rails, 'needs': needs})

json.dump({'weapons': out, 'problems': prob}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
