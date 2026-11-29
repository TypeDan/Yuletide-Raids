"""Generate Yuletide lobby controls using the game's existing enum descriptors."""
from pathlib import Path
import csv
import hashlib
import xml.etree.ElementTree as E

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / 'assets/scar/winconditions/ags_game_mode.rdo'
tree = E.parse(PATH)
sections = tree.find('.//DataProperty[@Name="m_optionSections"]')
owner = tree.find('.//DataObject[@Type="WinCondition::OptionsUIDescriptor"]').get('Id')
parts = {f'm_modPart{i}': n for i, n in enumerate([2056381930, 1258026464, 914958226, 210390474])}
strings = {
    '2003': 'Present: the collecting team shares gold.',
    '2004': 'Present: the collecting team pays gold to its enemies.',
    '2008': 'Father Christmas arrives in 5 seconds!',
    '2011': 'Collect one golden token plus a random bonus outcome. Outcome chances are set in the lobby. Deposits appear on nearby clear ground.',
    '2015': 'Father Christmas and his nine reindeer deliver golden presents. First visit at 1:00; repeat visits default to every five minutes and can be changed in the lobby. Blocked convoys phase to clear ground.',
    '2021': 'Collect one golden token plus a random bonus outcome. Spend the token in the Golden presents menu.',
}

def uid(key):
    return str(int.from_bytes(hashlib.sha256(('yuletide-lobby:' + key).encode()).digest()[:8], 'big'))

def prop(parent, name, kind, value=None):
    attrs = dict(Name=name, Type=kind)
    if value is not None:
        attrs['Value'] = str(value)
    return E.SubElement(parent, 'DataProperty', attrs)

def loc(parent, field, key, text):
    strings[str(key)] = text
    field_id = uid(parent.get('Id') + ':' + field)
    p = prop(parent, field, 'Object')
    E.SubElement(p, 'DataValue', Name='util::ReflectLocString').text = field_id
    o = E.SubElement(p, 'DataObject', Name='', Type='util::ReflectLocString', Id=field_id, OwnerId=parent.get('Id'))
    for name, value in parts.items():
        prop(o, name, 'UInt32', value)
    prop(o, 'm_locStringKey', 'Int32', key)

def section(key, label_id, label):
    ident = uid(key)
    for child in list(sections):
        if child.get('Id') == ident or child.tag == 'DataValue' and child.text == ident:
            sections.remove(child)
    E.SubElement(sections, 'DataValue', Name='WinCondition::OptionSectionUIDescriptor').text = ident
    o = E.SubElement(sections, 'DataObject', Name='', Type='WinCondition::OptionSectionUIDescriptor', Id=ident, OwnerId=owner)
    prop(o, 'm_featured', 'Bool', 'false')
    prop(o, 'm_key', 'String', key)
    options = prop(o, 'm_options', 'Object')
    loc(o, 'm_feName', label_id, label)
    return o, options

def option(section, key, label_id, label, help_text, values, default):
    owner, options = section
    ident = uid(key)
    descriptor = 'WinCondition::IntegerOptionUIDescriptor'
    E.SubElement(options, 'DataValue', Name=descriptor).text = ident
    o = E.SubElement(options, 'DataObject', Name='', Type=descriptor, Id=ident, OwnerId=owner.get('Id'))
    prop(o, '#BaseTypes', 'String', 'WinCondition::OptionUIDescriptor#0|')
    prop(o, 'm_key', 'String', key)
    prop(o, 'm_minValue', 'Int32', min(values))
    prop(o, 'm_maxValue', 'Int32', max(values))
    prop(o, 'm_incrementValue', 'Int32', 5 if key.endswith('_weight') else 1)
    prop(o, 'm_defaultValue', 'Int32', default)
    # Guests resolve option fields against their own installed base-game strings.
    native_keys = {3114: 11078510, 3102: 2956, 3104: 2957, 3106: 999138,
                   3108: 11096699, 3110: 11119542, 3112: 11119538, 3122: 999188}
    native_key = native_keys.get(label_id)
    if native_key is None:
        slot = int(key.removeprefix('starting_tokens_'))
        assert 1 <= slot <= 8
        native_key = 11159587 + slot - 1
    for field in ('m_feSummaryName', 'm_feName', 'm_feDescriptionTooltip'):
        loc(o, field, label_id, label)
        obj = o.find(f'./DataProperty[@Name="{field}"]/DataObject')
        for part in parts:
            obj.find(f'./DataProperty[@Name="{part}"]').set('Value', '0')
        obj.find('./DataProperty[@Name="m_locStringKey"]').set('Value', str(native_key))

visits = section('section_yuletide', 3100, 'Santa visits and present odds')
option(visits, 'visit_interval_minutes', 3114, 'Visit gap (min)',
       'Minutes between Santa arrivals: 1-20, default 5. The first visit stays at 1:00. Four bell bursts start five seconds before each arrival. A new visit waits for the previous delivery to finish if necessary.',
       range(1, 21), 5)
for key, label_id, label, default in (
    ('minimum_presents', 3102, 'Minimum gifts', 8),
    ('maximum_presents', 3104, 'Maximum gifts', 12),
):
    option(visits, key, label_id, label,
           'Santa first arrives at 1:00; repeat visits use Visit gap (min), default 5. Four bell bursts start five seconds beforehand. Choose 1-20 gifts per visit. Reversed minimum/maximum values are swapped. Every pickup gives one golden token plus a bonus outcome.',
           range(1, 21), default)
outcomes = visits
for key, label_id, label, default in (
    ('team_gold_weight', 3106, 'Team gold weight', 60),
    ('enemy_gold_weight', 3108, 'Enemy gift weight', 20),
    ('gold_deposit_weight', 3110, 'Gold ore weight', 10),
    ('stone_deposit_weight', 3112, 'Stone ore weight', 10),
):
    option(outcomes, key, label_id, label,
           'Bonus outcome weight. Defaults 60/20/10/10 give 60%/20%/10%/10%. Chance is this weight divided by the total. Zero disables an outcome; all zero means golden tokens only. Enemy gifts split one 100/150/200/300 gold pot among living enemies and split one equal deduction among your living team, using the collector\'s age. Gold cannot fall below zero; unpaid shares are not charged to other allies.',
           range(0, 101, 5), default)

wallets = section('section_yuletide_wallets', 3120, 'Tokens: players 1-4 (-1 = default)')
wallets_high = section('section_yuletide_wallets_high', 3140, 'Tokens: players 5-8 (-1 = default)')
amounts = list(range(21)) + [25, 50, 100]
option(wallets, 'starting_tokens', 3122, 'Default tokens',
       'Golden tokens given to every player at match start unless their lobby-slot override is set. The default is zero.', amounts, 0)
for slot in range(1, 9):
    option(wallets if slot <= 4 else wallets_high, f'starting_tokens_{slot}', 3124 + (slot - 1) * 2, f'Player {slot}',
           f'Starting golden tokens for lobby slot {slot}, including the host and AI. Default uses the Default tokens amount in the players 1-4 group.', [-1] + amounts, -1)

# Keep Santa's three columns immediately after the player settings row.
custom_ids = {uid(key) for key in ('section_yuletide', 'section_yuletide_wallets', 'section_yuletide_wallets_high')}
custom = [child for child in sections if child.get('Id') in custom_ids or child.tag == 'DataValue' and child.text in custom_ids]
for child in custom:
    sections.remove(child)
population = next(child for child in sections.findall('DataObject') if child.find("DataProperty[@Name='m_key']").get('Value') == 'section_outer_population_settings')
offset = list(sections).index(population) + 1
for index, child in enumerate(custom):
    sections.insert(offset + index, child)

ids = [o.get('Id') for o in tree.iter('DataObject')]
assert len(ids) == len(set(ids)), 'Duplicate object identifiers'
E.indent(tree, space='  ')
tree.write(PATH, encoding='utf-8', xml_declaration=True)
for path in (ROOT / 'assets/locdb').glob('*.csv'):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.reader(f))
    existing = {row[0]: row for row in rows[1:] if row}
    for key, value in strings.items():
        if key in existing:
            existing[key][-1] = value
        else:
            rows.append([key] + [''] * (len(rows[0]) - 2) + [value])
    with path.open('w', encoding='utf-8', newline='') as f:
        csv.writer(f).writerows(rows)
print('Generated delivery weights, 1-20 gift bounds, common and eight lobby-slot starting wallets.')
