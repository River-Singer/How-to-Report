"""Deterministic local SVG fixtures; no business/model/Office execution."""
from __future__ import annotations
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "skill-src/how-to-report/scripts"))
from svg_asset_validator import PROFILE, LIMITS, validate_svg_bytes
from presentation_visual_assets import visual_items, VisualAssetSnapshot
from svg_to_pptx.pptx_package.media import render_svg_bytes
from svg_to_pptx.drawingml.elements import convert_image
from svg_to_pptx.drawingml.context import ConvertContext
from svg_to_pptx.pptx_package.slide_xml import create_slide_xml_with_svg
from PIL import Image


def svg(body, box="0 0 64 64"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>'.encode()


RAW = svg('<rect x="8" y="8" width="48" height="48" fill="#0756B8"/><rect x="24" y="24" width="16" height="16" fill="#FFFFFF"/>')


def item(raw=RAW):
    return {"id": "illustration", "version": 1, "type": "illustration", "path": "figure.svg",
        "sha256": hashlib.sha256(raw).hexdigest(), "media_type": "image/svg+xml", "profile": PROFILE,
        "editability_target": "vector_picture", "alt_text": "Synthetic colored geometry",
        "source": {"kind": "supplied", "ref": "engineering fixture"},
        "request": {"purpose": "Test local picture", "subject": "Two squares", "must_communicate": ["Nested shapes"],
        "must_not_imply": ["Actual business measurement"], "composition": "Centered with margin", "background": "transparent", "aspect_ratio": 1,
        "palette": ["#0756B8", "#FFFFFF"]}}


class VisualAssetTests(unittest.TestCase):
    def test_profile_rejects_render_ignored_root_transform_and_nested_graphics(self):
        ignored_root = RAW.replace(b'viewBox="0 0 64 64"', b'viewBox="0 0 64 64" transform="translate(10 10)"')
        nested = svg('<rect x="8" y="8" width="10" height="10"><rect x="40" y="40" width="10" height="10"/></rect>')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for raw, diagnostic in [(ignored_root, 'root transform'), (nested, 'graphic children')]:
                (root/'figure.svg').write_bytes(raw)
                before = {p.name:p.read_bytes() for p in root.iterdir()}
                with self.assertRaisesRegex(ValueError, diagnostic):
                    VisualAssetSnapshot({'assets':{'visual':{'version':'0.1','items':[item(raw)]}}}, root).prepare('illustration')
                self.assertEqual(before, {p.name:p.read_bytes() for p in root.iterdir()})
        # An actual supported g transform must not be rejected with the root form.
        normalized, observation = validate_svg_bytes(svg('<g transform="translate(10 10)"><rect x="8" y="8" width="10" height="10"><title>Square</title></rect></g>'))
        png, preview = render_svg_bytes(normalized, *observation['preview_size'])
        self.assertEqual(preview['alpha_bbox'], [18,18,28,28])
        self.assertEqual(Image.open(io.BytesIO(png)).getpixel((20,20)), (0,0,0,255))

    def test_legacy_assets_without_visual_opt_in_remain_usable(self):
        for assets in [None, [], ['old-metadata'], 'historical', 9]:
            with self.subTest(assets=assets):
                document = {'schema_version':'0.1', 'project_id':'legacy', 'revision':1,
                            'brief':{}, 'pages':[], 'assets':assets}
                from presentation_document import validate_document
                validate_document(document)
                snapshot = VisualAssetSnapshot(document, None)
                self.assertEqual(snapshot.receipt()['items'], [])
                self.assertTrue(snapshot.stable())
        document = {'assets':{'visual':{'version':'0.1','items':[]}}}
        snapshot = VisualAssetSnapshot(document, None)
        document['assets'] = None
        with self.assertRaisesRegex(ValueError, 'declaration changed'):
            snapshot.stable()

    def test_profile_picture_crop_and_meet_use_normalized_media_ratio(self):
        # Accepted source viewport differs 0.25% from viewBox; normalized media
        # becomes exactly 2:1, so the native picture must use that same ratio.
        raw = svg('<rect x="10" y="10" width="380" height="180"/>', '0 0 400 200').replace(b'viewBox=', b'width="400" height="199.5" viewBox=')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/'figure.svg').write_bytes(raw)
            for mode in ['slice', 'meet']:
                element=ET.fromstring(f'<image xmlns="http://www.w3.org/2000/svg" href="figure.svg" x="0" y="0" width="200" height="200" preserveAspectRatio="xMidYMid {mode}" data-pptx-svg-profile="{PROFILE}"/>')
                context=ConvertContext(svg_dir=root, resource_root=root)
                xml=convert_image(element,context).xml
                if mode == 'slice':
                    self.assertIn('<a:srcRect l="25000" t="0" r="25000" b="0"/>',xml)
                else:
                    self.assertIn('<a:off x="0" y="476250"/>',xml)
                    self.assertIn('<a:ext cx="1905000" cy="952500"/>',xml)
                for name,data in context.media_files.items():
                    if name.endswith('.png'):
                        self.assertEqual(Image.open(io.BytesIO(data)).size,(400,200))
                    elif name.endswith('.svg'):
                        viewport=ET.fromstring(data)
                        self.assertEqual((viewport.get('width'),viewport.get('height')),('400','200'))
                self.assertEqual((root/'figure.svg').read_bytes(),raw)

    def test_optional_renderer_failure_is_a_located_error_without_writes(self):
        from types import SimpleNamespace
        from svg_to_pptx.pptx_package import media
        fake_drawing=SimpleNamespace(width=64,height=64,scale=lambda *_:None)
        missing=SimpleNamespace(drawToPIL=lambda *a,**k: (_ for _ in ()).throw(ImportError('rlPyCairo missing')))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); (root/'figure.svg').write_bytes(RAW)
            document={'assets':{'visual':{'version':'0.1','items':[item()]}}}
            with patch.object(media,'PNG_RENDERER','svglib'), patch.object(media,'svg2rlg',return_value=fake_drawing,create=True), patch.object(media,'renderPM',missing,create=True):
                with self.assertRaisesRegex(ValueError,'rlPyCairo missing.*requirements-svg-assets'):
                    VisualAssetSnapshot(document,root).prepare('illustration')
            self.assertEqual({p.name:p.read_bytes() for p in root.iterdir()},{'figure.svg':RAW})

    def test_actual_preview_transparency_white_and_idempotent_source(self):
        normalized, observed = validate_svg_bytes(RAW)
        self.assertEqual(validate_svg_bytes(normalized)[0], normalized)
        png, preview = render_svg_bytes(normalized, *observed["preview_size"])
        image = Image.open(io.BytesIO(png))
        self.assertEqual(image.size, (64, 64)); self.assertEqual(image.mode, "RGBA")
        self.assertEqual(image.getpixel((0,0))[3], 0)
        self.assertEqual(image.getpixel((32,32)), (255,255,255,255))
        self.assertEqual(image.getpixel((12,12)), (7,86,184,255))
        self.assertEqual(preview["alpha_bbox"], [8,8,56,56])
        normalized, observed = validate_svg_bytes(svg('<circle cx="32" cy="32" r="15" fill="#FFFFFF"/>'))
        png, _ = render_svg_bytes(normalized, *observed['preview_size'])
        image=Image.open(io.BytesIO(png))
        pixels=[image.getpixel((x,y)) for y in range(image.height) for x in range(image.width)]
        edges=[pixel for pixel in pixels if 0 < pixel[3] < 255]
        self.assertTrue(edges)
        self.assertTrue(all(pixel[:3] == (255,255,255) for pixel in edges), 'PNG must contain straight-alpha white edges')

    def test_shapes_paths_local_use_negative_origin_and_non_square(self):
        bodies = ['<circle cx="32" cy="32" r="15"/>', '<ellipse cx="32" cy="32" rx="10" ry="15"/>',
            '<rect x="10" y="10" width="40" height="30" rx="4"/>',
            '<polygon points="10,10 50,10 30,50"/>', '<polyline points="10,10 30,40 50,10" fill="none" stroke="#000000"/>',
            '<line x1="10" y1="10" x2="50" y2="50" stroke="#000000"/>',
            '<path d="M10 10 L50 10 Q50 50 10 50 Z"/>',
            '<path d="M10 10 C10 40 20 45 30 30 S40 10 50 20 L50 50 Z"/>',
            '<g transform="translate(10 10) scale(.5)"><rect width="60" height="60"/></g>',
            '<defs><circle id="dot" cx="15" cy="15" r="8"/></defs><use href="#dot" x="10" y="10"/>',
            '<defs><symbol id="s" viewBox="0 0 10 10"><rect x="1" y="1" width="8" height="8"/></symbol></defs><use href="#s" x="10" y="10" width="40" height="40"/>']
        for body in bodies:
            with self.subTest(body=body):
                normalized, observed = validate_svg_bytes(svg(body))
                png, _ = render_svg_bytes(normalized, *observed["preview_size"])
                self.assertIsNotNone(Image.open(io.BytesIO(png)).getchannel("A").getbbox())
        normalized, observed = validate_svg_bytes(svg('<rect x="-8" y="-8" width="20" height="12"/>', "-10 -10 40 20"))
        png, _ = render_svg_bytes(normalized, *observed["preview_size"])
        self.assertEqual(Image.open(io.BytesIO(png)).size, (40,20))

    def test_xml_and_unsupported_features_fail_closed(self):
        bodies = ['<script/>','<foreignObject/>','<a/>','<image href="file:///a"/>','<animate/>', '<style/>',
                  '<filter/>','<clipPath/>','<linearGradient/>','<mask/>','<text>Hidden</text>',
                  '<rect width="10" height="10" onclick="bad()"/>','<rect width="10" height="10" style="fill:red"/>',
                  '<rect width="10" height="10" fill="url(#x)"/>','<rect width="10" height="10" fill="currentColor"/>',
                  '<use href="https://example.org/a.svg#b"/>','<use href="#absent"/>',
                  '<g id="a"><use href="#a"/></g>', '<g id="a"/><g id="a"/>',
                  '<path d="M0 0 A10 10 0 0 1 20 20"/>','<path d="M10 10 L20 20 garbage"/>',
                  '<rect x="NaN" width="10" height="10"/>','<rect width="1e309" height="10"/>',
                  '<g transform="scale(1) garbage"><circle r="2"/></g>',
                  '<rect width="10" height="10" data-pptx-svg-profile="pass"/>']
        bodies += ['<rect width="10" height="10" opacity="0.5"/>',
                   '<rect width="10" height="10" fill-opacity="0.5"/>',
                   '<rect width="10" height="10" stroke="#000000" stroke-opacity="0.5"/>']
        for body in bodies:
            with self.subTest(body=body), self.assertRaises(ValueError):
                validate_svg_bytes(svg(body))
        for raw in [b'<!DOCTYPE svg [<!ENTITY x "abc">]>'+RAW, b'<?xml-stylesheet href="https://a"?>'+RAW,
                    RAW.decode().encode('utf-16'), b'<svg xmlns="wrong"/>']:
            with self.subTest(raw=raw[:60]), self.assertRaises(ValueError):
                validate_svg_bytes(raw)

    def test_geometry_complexity_and_empty_preview_refusals(self):
        for raw in [svg('<rect x="63" y="4" width="4" height="4"/>'), svg('<circle cx="32" cy="32" r="31" stroke="#000000" stroke-width="4"/>'),
                    svg('<path d="M10 10"/>'), svg('<g>'*21+'</g>'*21),
                    svg('<circle cx="30" cy="30" r="2"/>'*513), b' '* (LIMITS['bytes']+1),
                    svg('<rect width="0" height="10"/>'), svg('<defs><circle r="1"/></defs>')]:
            with self.assertRaises(ValueError): validate_svg_bytes(raw)
        normalized, observed = validate_svg_bytes(svg('<rect x="8" y="8" width="40" height="40" fill-opacity="0"/>'))
        with self.assertRaisesRegex(ValueError, 'visible pixels'): render_svg_bytes(normalized,*observed['preview_size'])
        with patch('svg_to_pptx.pptx_package.media.PNG_RENDERER', None):
            with self.assertRaisesRegex(ValueError,'renderer'): render_svg_bytes(RAW,64,64)

    def test_budgets_are_measured_on_expansion_and_commands(self):
        body='<circle cx="32" cy="32" r="2"/>'
        self.assertEqual(validate_svg_bytes(svg(body*511))[1]['elements'],512)
        path='M8 8 '+' '.join('L56 56' if i%2 else 'L8 56' for i in range(4095))
        self.assertEqual(validate_svg_bytes(svg(f'<path d="{path}"/>'))[1]['path_commands'],4096)
        with self.assertRaisesRegex(ValueError,'command budget'):
            validate_svg_bytes(svg(f'<path d="{path} L8 8"/>'))
        definitions='<g id="n0"><circle cx="32" cy="32" r="2"/></g>'
        for i in range(1,10): definitions+=f'<g id="n{i}"><use href="#n{i-1}"/><use href="#n{i-1}"/></g>'
        with self.assertRaisesRegex(ValueError,'budget'):
            validate_svg_bytes(svg(f'<defs>{definitions}</defs><use href="#n9"/>'))

    def test_source_identity_palette_and_renderer_failure_do_not_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/'figure.svg').write_bytes(RAW)
            baseline={p.name:p.read_bytes() for p in root.iterdir()}
            declaration=item(); declaration['request']['palette']=['#FFFFFF']
            with self.assertRaisesRegex(ValueError,'palette'):
                VisualAssetSnapshot({'assets':{'visual':{'version':'0.1','items':[declaration]}}},root).prepare('illustration')
            declaration=item(); declaration['request']['aspect_ratio']=2
            with self.assertRaisesRegex(ValueError,'aspect_ratio'):
                VisualAssetSnapshot({'assets':{'visual':{'version':'0.1','items':[declaration]}}},root).prepare('illustration')
            with patch('presentation_visual_assets.render_svg_bytes',side_effect=ValueError('preview refused')):
                with self.assertRaisesRegex(ValueError,'preview refused'):
                    VisualAssetSnapshot({'assets':{'visual':{'version':'0.1','items':[item()]}}},root).prepare('illustration')
            self.assertEqual(baseline,{p.name:p.read_bytes() for p in root.iterdir()})

    def test_default_fill_is_checked_and_group_opacity_not_silently_ignored(self):
        raw=svg('<rect x="8" y="8" width="40" height="40"/>')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/'figure.svg').write_bytes(raw)
            declaration=item(raw)
            with self.assertRaisesRegex(ValueError,'palette'):
                VisualAssetSnapshot({'assets':{'visual':{'version':'0.1','items':[declaration]}}},root).prepare('illustration')
        with self.assertRaisesRegex(ValueError,'opacity'):
            validate_svg_bytes(svg('<g opacity="0"><rect x="8" y="8" width="40" height="40"/></g>'))

    def test_snapshot_exact_bytes_uses_and_mid_build_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/'figure.svg').write_bytes(RAW)
            doc={'assets':{'visual':{'version':'0.1','items':[item()]}}}
            snap=VisualAssetSnapshot(doc,root); result=snap.image('illustration','p1','visual')
            self.assertEqual(len(result['files']),3); self.assertTrue(snap.stable())
            self.assertEqual(snap.receipt()['items'][0]['uses'],[{'asset_id':'illustration','page_id':'p1','node_id':'visual'}])
            (root/'figure.svg').write_bytes(RAW+b' ')
            with self.assertRaisesRegex(ValueError,'changed'): snap.stable()
            with self.assertRaisesRegex(ValueError,'SHA-256'): VisualAssetSnapshot(doc,root).prepare('illustration')
            (root/'figure.svg').write_bytes(RAW)
            changed=VisualAssetSnapshot(doc,root); changed.prepare('illustration'); doc['assets']['visual']['items'][0]['version']=2
            with self.assertRaisesRegex(ValueError,'declaration changed'): changed.stable()

    def test_malformed_declarations_paths_and_request_are_structured_errors(self):
        for key, values in {'id':[[],{},None], 'version':[True,0,[],None], 'type':[[],{},'chart'],
                            'profile':[[],{},'future'], 'path':['../a.svg','C:/a.svg','//server/a.svg','file.svg:stream','a.png'],
                            'source':[{},[],{'kind':[], 'ref':'x'}], 'request':[{},[],None]}.items():
            for value in values:
                with self.subTest(key=key,value=value):
                    value_item=item(); value_item[key]=value
                    with self.assertRaises(ValueError): visual_items({'assets':{'visual':{'version':'0.1','items':[value_item]}}})
        for version in [[],{},None,True,'99']:
            with self.assertRaises(ValueError): visual_items({'assets':{'visual':{'version':version,'items':[]}}})

    def test_single_pic_dual_resource_and_legacy_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/'figure.svg').write_bytes(RAW)
            element=ET.fromstring(f'<image xmlns="http://www.w3.org/2000/svg" href="figure.svg" x="0" y="0" width="100" height="50" preserveAspectRatio="xMidYMid slice" data-pptx-svg-profile="{PROFILE}"/>')
            ctx=ConvertContext(svg_dir=root,resource_root=root)
            result=convert_image(element,ctx)
            self.assertEqual(result.xml.count('<p:pic>'),1)
            self.assertIn('asvg:svgBlip',result.xml); self.assertIn('srcRect',result.xml)
            self.assertEqual({Path(name).suffix for name in ctx.media_files},{'.svg','.png'})
            self.assertEqual(len(ctx.rel_entries),2)
            for name,data in ctx.media_files.items():
                if name.endswith('.png'):
                    im=Image.open(io.BytesIO(data)); self.assertEqual(im.getpixel((0,0))[3],0)
            element.attrib.pop('data-pptx-svg-profile'); legacy=ConvertContext(svg_dir=root,resource_root=root)
            self.assertNotIn('svgBlip',convert_image(element,legacy).xml)
            self.assertEqual(len(legacy.media_files),1)
            for marker in ['future','']:
                element.set('data-pptx-svg-profile',marker)
                with self.assertRaises(ValueError): convert_image(element,ConvertContext(svg_dir=root,resource_root=root))

    def test_full_page_dual_blip_stays_one_picture(self):
        xml=create_slide_xml_with_svg(1,'rId2','rId3',100,100,transition=None)
        self.assertEqual(xml.count('<p:pic>'),1); self.assertEqual(xml.count('asvg:svgBlip'),1)
        self.assertIn('96DAC541-7B7A-43D3-8B79-37D633B846F1',xml)

    def test_actual_pptx_zip_has_png_and_svg_in_same_picture(self):
        from test_ppt_runtime import runtime, tokens, SVG
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); (root/'svg_output').mkdir(); (root/'images').mkdir()
            (root/'images/figure.svg').write_bytes(RAW)
            image=f'<image id="asset-picture" href="../images/figure.svg" x="100" y="120" width="200" height="200" data-pptx-svg-profile="{PROFILE}"/>'
            (root/'svg_output/01.svg').write_text(SVG.replace('</svg>',image+'</svg>'),encoding='utf-8')
            self.assertEqual(runtime.check_project(root,tokens())['status'],'pass')
            output=root/'exports/result.pptx'; runtime.export_project(root,output,tokens())
            with ZipFile(output) as archive:
                ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main','s':'http://schemas.microsoft.com/office/drawing/2016/SVG/main'}
                page=ET.fromstring(archive.read('ppt/slides/slide1.xml')); pics=page.findall('.//p:pic',ns)
                self.assertEqual(len(pics),1)
                blip=pics[0].find('.//a:blip',ns); vector=blip.find('.//s:svgBlip',ns)
                self.assertIsNotNone(vector)
                rels=ET.fromstring(archive.read('ppt/slides/_rels/slide1.xml.rels'))
                links={x.get('Id'):x.get('Target') for x in rels}
                r='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
                png=archive.read('ppt/'+links[blip.get(r)].removeprefix('../'))
                vector_bytes=archive.read('ppt/'+links[vector.get(r)].removeprefix('../'))
                expected,obs=validate_svg_bytes(RAW); expected_png,_=render_svg_bytes(expected,*obs['preview_size'])
                self.assertEqual(vector_bytes,expected); self.assertEqual(png,expected_png)
                self.assertIn('image/svg+xml',archive.read('[Content_Types].xml').decode())


if __name__ == '__main__': unittest.main()
