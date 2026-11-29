"""Catch text references that require another mod's localization to be installed."""
from pathlib import Path
import csv
import re
import uuid
import xml.etree.ElementTree as E

root = Path(__file__).resolve().parents[1]
project = E.parse(root / 'Yuletide Raids.aoe4mod')
identity = uuid.UUID(next(n.text for n in project.iter() if n.tag.endswith('}ID')))
parts = tuple(int.from_bytes(identity.bytes_le[i:i+4], 'little') for i in range(0,16,4))
with (root / 'assets/locdb/More Advanced Game Settings_en.csv').open(encoding='utf-8-sig', newline='') as f:
    rows = list(csv.reader(f))[1:]
strings = {row[0]: row[-1] for row in rows if row}
assert len(strings) == len(rows), 'Duplicate English string IDs'
checked = 0
for path in (root / 'assets').rglob('*'):
    if path.suffix not in ('.scar', '.rdo', '.xml', '.xaml'):
        continue
    text = path.read_text(encoding='utf-8-sig')
    for guid, key in re.findall(r'\$([\da-fA-F]{32}):(\d+)', text):
        assert guid.lower() == identity.hex, f'{path}: external mod text namespace {guid}'
        assert strings.get(key), f'{path}: missing English string {key}'
        checked += 1
    if path.suffix == '.scar':
        for key in re.findall(r'Yule_Notify\((\d+)\)', text):
            assert strings.get(key), f'{path}: missing event string {key}'
            checked += 1
    if path.suffix == '.rdo':
        for obj in E.fromstring(text).iter('DataObject'):
            if obj.get('Type') != 'util::ReflectLocString':
                continue
            actual = tuple(int(obj.find(f'./DataProperty[@Name="m_modPart{i}"]').get('Value')) for i in range(4))
            key = obj.find('./DataProperty[@Name="m_locStringKey"]').get('Value')
            if actual == (0, 0, 0, 0):
                native = {11078510, 2956, 2957, 999138, 11096699, 11119542, 11119538, 999188, *range(11159587, 11159595)}
                assert int(key) in native, f'{path}: unknown base-game string {key}'
                checked += 1
                continue
            assert actual == parts, f'{path}: external descriptor text namespace {actual}'
            assert strings.get(key), f'{path}: missing descriptor string {key}'
            checked += 1
main = (root / 'assets/scar/christmas/yuletide.scar').read_text()
assert f'YULE_LOC = "${identity.hex}:"' in main
# Numeric lobby controls have no separate label for each possible value.
# Verify the required fields themselves so missing labels cannot hide in the total.
lobby = E.parse(root / 'assets/scar/winconditions/ags_game_mode.rdo')
controls = {}
for control in lobby.iter('DataObject'):
    if control.get('Type') == 'WinCondition::IntegerOptionUIDescriptor':
        controls[control.find('./DataProperty[@Name="m_key"]').get('Value')] = control
required = {'visit_interval_minutes', 'minimum_presents', 'maximum_presents',
            *(f'starting_tokens_{slot}' for slot in range(1, 9))}
assert required <= controls.keys(), f'Missing lobby controls: {required - controls.keys()}'
for key, control in controls.items():
    for field in ('m_feName', 'm_feSummaryName', 'm_feDescriptionTooltip'):
        assert control.find(f'./DataProperty[@Name="{field}"]/DataObject[@Type="util::ReflectLocString"]') is not None, (key, field)
for key in range(2001, 2009):
    assert strings.get(str(key)), f'Missing Yuletide event string {key}' 
print(f'PASS: {checked} text references validated against Yuletide English strings or known base-game keys.')
