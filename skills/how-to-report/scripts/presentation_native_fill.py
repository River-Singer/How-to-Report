"""Read a narrowly supported native freeform's stored RGB fill, not its pixels."""
from __future__ import annotations

from io import BytesIO
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'


def srgb(value, *, canonical=False):
    if not isinstance(value, str) or re.fullmatch(r'[0-9a-fA-F]{6}', value) is None:
        raise ValueError('fill RGB must be exactly six hexadecimal digits without # or alpha')
    if canonical and value != value.upper():
        raise ValueError('fill evidence RGB must use canonical uppercase digits')
    return value.upper()


def _closed_path(path):
    if path.get('fill', 'norm') != 'norm':
        raise ValueError('fill edit requires normal filled custom paths')
    active = False
    points = []
    closed = 0
    for item in path:
        command = item.tag.removeprefix('{' + A + '}')
        if item.tag != '{' + A + '}' + command:
            raise ValueError('unsupported custom path namespace')
        if command == 'moveTo':
            if active:
                raise ValueError('custom path subpaths must close before another move')
            active, points = True, []
        elif command == 'close':
            if not active or len(points) < 3:
                raise ValueError('fill edit requires a closed area, not a line-only custom path')
            origin = points[0]
            vectors = [(x - origin[0], y - origin[1]) for x, y in points[1:]]
            direction = next((v for v in vectors if v != (0, 0)), (0, 0))
            if not any(direction[0] * v[1] != direction[1] * v[0] for v in vectors):
                raise ValueError('fill edit refuses collinear line-only custom paths')
            active = False
            closed += 1
            if len(item):
                raise ValueError('unexpected children on path close')
            continue
        elif command not in {'lnTo', 'quadBezTo', 'cubicBezTo'} or not active:
            raise ValueError('fill edit supports closed literal move/line/Bezier paths only')
        expected = {'moveTo': 1, 'lnTo': 1, 'quadBezTo': 2, 'cubicBezTo': 3}[command]
        children = list(item)
        if len(children) != expected or any(p.tag != '{' + A + '}pt' for p in children):
            raise ValueError('malformed native custom path command')
        for point in children:
            coordinates = [point.get(axis) for axis in ('x', 'y')]
            if any(not isinstance(v, str) or re.fullmatch(r'-?\d{1,18}', v) is None for v in coordinates):
                raise ValueError('fill edit requires bounded literal integer path coordinates')
            points.append(tuple(int(v) for v in coordinates))
    if active or not closed:
        raise ValueError('fill edit requires closed custom paths')


def shape_fill(raw, part, native_id):
    """Return canonical RGB for one slide-local, explicit opaque custom shape.

    This checks stored direct fill and a bounded path representation. It does not
    prove visibility, non-self-intersection, inherited effects, or exact geometry.
    """
    if not isinstance(part, str) or not part or not isinstance(native_id, str) or not native_id:
        raise ValueError('fill edit requires explicit part and native ID')
    try:
        with ZipFile(BytesIO(raw)) as package:
            if package.namelist().count(part) != 1:
                raise ValueError('native fill part must occur exactly once in the ZIP')
            tree = ET.fromstring(package.read(part))
    except (BadZipFile, KeyError, ET.ParseError) as exc:
        raise ValueError(f'cannot inspect native fill: {exc}') from exc
    if tree.tag != '{' + P + '}sld':
        raise ValueError('fill edits require slide-local shapes, not layout/master objects')
    addresses = [n for n in tree.iter('{' + P + '}cNvPr') if n.get('id') == native_id]
    shapes = [s for s in tree.iter('{' + P + '}sp')
              if s.find('{' + P + '}nvSpPr/{' + P + '}cNvPr') in addresses]
    if len(addresses) != 1 or len(shapes) != 1:
        raise ValueError('fill edit must identify exactly one native freeform, not a group/picture or duplicate ID')
    shape = shapes[0]
    if shape.find('{' + P + '}nvSpPr/{' + P + '}nvPr/{' + P + '}ph') is not None:
        raise ValueError('fill edit does not support placeholders')
    properties = shape.findall('{' + P + '}spPr')
    if len(properties) != 1:
        raise ValueError('fill edit requires explicit shape properties')
    properties = properties[0]
    geometry = properties.findall('{' + A + '}custGeom')
    if len(geometry) != 1 or properties.find('{' + A + '}prstGeom') is not None:
        raise ValueError('fill edit only supports custom freeform geometry')
    lists = geometry[0].findall('{' + A + '}pathLst')
    if len(lists) != 1 or not len(lists[0]):
        raise ValueError('custom geometry must have a nonempty path list')
    for path in lists[0]:
        if path.tag != '{' + A + '}path':
            raise ValueError('unsupported custom path list member')
        _closed_path(path)
    choices = {'noFill', 'solidFill', 'gradFill', 'blipFill', 'pattFill', 'grpFill'}
    fills = [n for n in properties if n.tag in {'{' + A + '}' + name for name in choices}]
    if len(fills) != 1 or fills[0].tag != '{' + A + '}solidFill':
        raise ValueError('fill edit requires explicit solid RGB, not inherited/theme/gradient fill')
    colors = list(fills[0])
    if len(colors) != 1 or colors[0].tag != '{' + A + '}srgbClr':
        raise ValueError('fill edit requires direct srgbClr')
    modifiers = list(colors[0])
    if modifiers and not (len(modifiers) == 1 and modifiers[0].tag == '{' + A + '}alpha'
                          and modifiers[0].attrib == {'val': '100000'} and not len(modifiers[0])):
        raise ValueError('fill edit refuses transparency and color modifiers')
    return srgb(colors[0].get('val'))
