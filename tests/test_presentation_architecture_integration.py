"""Public computed/CLI integration; synthetic engineering inputs, no Office/model."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
OWN = PROJECT / 'skill-src/how-to-report'
sys.path[:0] = [str(OWN / 'scripts'), str(PROJECT / 'skill-src/shared/scripts')]
import presentation_compiler as compiler
from presentation_document import validate_document, apply_patch_to_document
from presentation_visual_assets import VisualAssetSnapshot
from presentation_palette import classic_style
from presentation_tables import table_catalog
from presentation_wireframes import compose_wireframe_document
from presentation_registration import lock_document
from svg_asset_validator import PROFILE
import ppt_runtime

RAW = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect x="8" y="8" width="48" height="48" fill="#0077C8"/><rect x="24" y="24" width="16" height="16" fill="#FFFFFF"/></svg>'


def asset():
    return {'id':'illustration','version':1,'type':'illustration','path':'figure.svg',
            'sha256':hashlib.sha256(RAW).hexdigest(),'media_type':'image/svg+xml','profile':PROFILE,
            'editability_target':'vector_picture','alt_text':'Synthetic nested squares',
            'source':{'kind':'supplied','ref':'engineering fixture'},
            'request':{'purpose':'Show integration','subject':'Two squares','must_communicate':['Nested shapes'],
                       'must_not_imply':['Business measurement'],'composition':'Centered','background':'transparent',
                       'aspect_ratio':1,'palette':['#0077C8','#FFFFFF']}}


def leaf(identifier, element, **kwargs):
    return {'id':identifier,'type':'leaf','element':element,**kwargs}


def page(identifier, children):
    return {'id':identifier,'kind':'layout','layout_version':'0.1','layout':{
        'id':identifier+'-root','type':'column','padding':50,'gap':20,'children':children}}


def author():
    first = page('message', [leaf('title',{'type':'text','text':'Observed only in this sample.'}),
        leaf('limit',{'type':'text','text':'Other sites remain untested.'}),
        leaf('picture',{'type':'image','asset_ref':'illustration','fit':'contain'},width=160,height=160)])
    first['design_brief']={'version':'0.1','audience_move':'Understand the boundary','messages':[
        {'node_id':'title','claim_kind':'synthesis','role':'primary','preserve_node_ids':['limit']}]}
    second = page('tables', [leaf('observations',deepcopy(table_catalog()['example']),sizing='intrinsic'),
        leaf('calendar',{'type':'component','component':'table','title':'Calendar intervals','columns':['Task','Time'],
             'rows':[['A',''],['B','']],'column_weights':[1,4],'compact':True,
             'gantt':{'column':1,'start':'2026-12-30','end':'2027-01-03','intervals':[
                 {'id':'a','row':0,'start':'2026-12-31','end':'2027-01-01','stroke_dash':'dash','end_marker':'arrow'},
                 {'id':'b','row':1,'start':'2027-01-03','end':'2027-01-03'}]}},sizing='intrinsic')])
    sequence = {'id':'sequence','type':'row','gap':80,'connect':'sequence',
        'connector_style':{'stroke_dash':'dash','start_marker':'circle','end_marker':'arrow'},
        'children':[leaf('from-shape',{'type':'shape','shape':'rect','fill':'primary'},width=160,height=80),
                    leaf('to-shape',{'type':'shape','shape':'rect','fill':'accent'},width=160,height=80)]}
    return {'schema_version':'0.1','project_id':'architecture-integration','revision':1,
            'brief':{'palette_id':'classic'},'sources':[],'facts':{},
            'assets':{'visual':{'version':'0.1','items':[asset()]}},
            'pages':[first,second,page('diagram',[sequence])]}


class ArchitectureIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='architecture-integration-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'figure.svg').write_bytes(RAW)

    def write(self,data):
        path=self.root/'author.json'
        path.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
        return path

    def cli(self,*args):
        env=dict(os.environ);env.pop('PYTHONPATH',None)
        return subprocess.run([sys.executable,'-X','utf8','-B',str(OWN/'scripts/report_engine.py'),*map(str,args)],
                              cwd=self.root,env=env,capture_output=True,encoding='utf-8')

    def test_real_cli_computed_mixed_native_export_and_actual_receipts(self):
        data=author();source=self.write(data);folder=self.root/'build';output=self.root/'mixed.pptx'
        result=self.cli('build','--input',source,'--output',folder,'--assets',self.root,'--geometry-policy','computed','--pptx',output)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        receipt=json.loads((folder/'engine-receipt.json').read_text(encoding='utf-8'))
        prepared=receipt['visual_assets']['items'][0]
        self.assertEqual(prepared['uses'],[{'asset_id':'illustration','page_id':'message','node_id':'picture'}])
        self.assertEqual(prepared['validation']['source_sha256'],hashlib.sha256(RAW).hexdigest())
        self.assertEqual(receipt['geometry_policy'],'computed')
        self.assertEqual(json.loads(source.read_text(encoding='utf-8')),data)
        diagnostics=json.loads((folder/'content-diagnostics.json').read_text(encoding='utf-8'))
        self.assertEqual(diagnostics['pages'][0]['message_contract']['messages'][0]['preserved'][0]['text'],'Other sites remain untested.')
        self.assertEqual(diagnostics['semantic_quality'],'not_assessed')
        tables=[m for m in receipt['pages'][1]['objects'] if m['kind']=='table']
        self.assertEqual(len(tables),2)
        report=json.loads((folder/receipt['pages'][1]['layout']['report_ref']).read_text(encoding='utf-8'))['report']
        self.assertEqual(report['tables'],[m['table'] for m in tables])
        self.assertEqual(tables[1]['table']['overlays'][0]['dates'],{'start':'2026-12-31','end':'2027-01-01'})
        for helper in ['presentation_message_contract.py','presentation_wireframes.py','presentation_visual_assets.py',
                       'svg_asset_validator.py','presentation_chart_chrome.py','presentation_tables.py','presentation_palette.py']:
            self.assertEqual(receipt['compiler_files'][helper],hashlib.sha256((OWN/'scripts'/helper).read_bytes()).hexdigest())
        self.assertIn('assets/design-system/palettes.json',receipt['data_dependencies'])
        ns=ppt_runtime.NS
        with ZipFile(output) as z:
            image_slide=ET.fromstring(z.read('ppt/slides/slide1.xml'))
            self.assertEqual(len(image_slide.findall('.//p:pic',ns)),1)
            pic=image_slide.find('.//p:pic',ns)
            self.assertIsNotNone(pic.find('.//{http://schemas.microsoft.com/office/drawing/2016/SVG/main}svgBlip'))
            media={name:z.read(name) for name in z.namelist() if name.startswith('ppt/media/')}
            self.assertEqual(sum(name.endswith('.svg') for name in media),1)
            self.assertEqual(sum(name.endswith('.png') for name in media),1)
            for name,raw in media.items():
                self.assertIn(raw,[p.read_bytes() for p in (folder/'images').iterdir()])
            table_slide=ET.fromstring(z.read('ppt/slides/slide2.xml'))
            native_tables=table_slide.findall('.//a:tbl',ns)
            self.assertEqual(len(native_tables),2)
            self.assertEqual([t.text for t in native_tables[0].findall('.//a:t',ns)], [c['text'] for c in tables[0]['table']['cells']])
            self.assertTrue(any(n.attrib == {'d':'600000','sp':'400000'} for n in table_slide.findall('.//p:sp/p:spPr/a:ln/a:custDash/a:ds',ns)))
            diagram=ET.fromstring(z.read('ppt/slides/slide3.xml'))
            connector=diagram.find('.//p:cxnSp',ns)
            self.assertIsNotNone(connector)
            self.assertEqual(connector.find('.//a:headEnd',ns).get('type'),'oval')
            self.assertEqual(connector.find('.//a:tailEnd',ns).get('type'),'triangle')
            self.assertEqual(connector.find('.//a:custDash/a:ds',ns).attrib, {'d':'600000','sp':'400000'})
            self.assertEqual(connector.find('.//a:ln',ns).get('w'),'9525')
            self.assertEqual(connector.find('.//a:ln/a:solidFill/a:srgbClr',ns).get('val'),classic_style('diagram')['line_color'][1:])

    def test_visual_cli_preview_new_output_and_failure_preserve_sources(self):
        source=self.write(author());before=source.read_bytes()
        output=self.root/'preview'
        result=self.cli('visual-validate','--input',source,'--output',output)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        report=json.loads((output/'visual-assets.json').read_text(encoding='utf-8'))
        self.assertFalse(report['bound_to_pages'])
        self.assertEqual(report['assets']['items'][0]['uses'],[])
        frozen={p.relative_to(output).as_posix():p.read_bytes() for p in output.rglob('*') if p.is_file()}
        self.assertNotEqual(self.cli('visual-validate','--input',source,'--output',output).returncode,0)
        self.assertEqual(frozen,{p.relative_to(output).as_posix():p.read_bytes() for p in output.rglob('*') if p.is_file()})
        (self.root/'figure.svg').write_bytes(RAW.replace(b'48',b'47'))
        self.assertNotEqual(self.cli('visual-validate','--input',source,'--output',self.root/'invalid').returncode,0)
        self.assertFalse((self.root/'invalid').exists());self.assertEqual(source.read_bytes(),before)

    def test_asset_ref_closed_target_and_unknown_ref_rejected(self):
        cases=[]
        data=author();data['pages'][0]['layout']['children'][2]['element']['path']='figure.svg';cases.append(data)
        data=author();data['pages'][0]['layout']['children'][2]['element']['asset_ref']='missing';cases.append(data)
        data=author();data['pages'][0]={'id':'scene','kind':'scene','elements':[{'id':'bad','type':'image','frame':[0,0,50,50],'asset_ref':'illustration'}]};cases.append(data)
        for index,data in enumerate(cases):
            with self.subTest(index=index),self.assertRaisesRegex(ValueError,'asset_ref'):
                compiler.build_project(data,self.root/str(index),asset_root=self.root,geometry_policy='computed')
            self.assertFalse((self.root/str(index)).exists())

    def test_source_change_before_publication_rejects_without_output(self):
        original=VisualAssetSnapshot.image
        def replace_source(snapshot,*args):
            prepared=original(snapshot,*args)
            (self.root/'figure.svg').write_bytes(RAW+b'\n')
            return prepared
        with patch.object(VisualAssetSnapshot,'image',replace_source),self.assertRaisesRegex(ValueError,'changed during build'):
            compiler.build_project(author(),self.root/'changed',asset_root=self.root,geometry_policy='computed')
        self.assertFalse((self.root/'changed').exists())

    def test_unused_declaration_unread_and_asset_change_affects_real_uses(self):
        data=author();unused=asset();unused.update(id='unused',path='not-present.svg')
        data['assets']['visual']['items'].append(unused)
        receipt=compiler.build_project(data,self.root/'unused',asset_root=self.root,geometry_policy='computed')
        self.assertEqual(receipt['visual_assets']['unused_asset_ids'],['unused'])
        changed=apply_patch_to_document(data,[{'op':'replace','path':'/assets/visual/items/0/alt_text','value':'Updated alt'}],1,'update')
        self.assertEqual(changed['_patch_history'][-1]['affected_pages'],['message'])
        changed=apply_patch_to_document(data,[{'op':'replace','path':'/assets/visual/items/1/alt_text','value':'Unused alt'}],1,'unused-update')
        self.assertEqual(changed['_patch_history'][-1]['affected_pages'],[])

    def test_connector_closed_style_and_required_qualifier_not_bypassed(self):
        for style in [{'stroke_dash':'wave'},{'start_marker':'square'},{'end_marker':'circle','arrow':True},{'stroke_width':True},{'x':1}]:
            data=author();data['pages'][2]['layout']['children'][0]['connector_style']=style
            with self.subTest(style=style),self.assertRaises(ValueError): validate_document(data)
        data=author();data['pages'][0]['layout']['children'][1]['element']['style']={'color':'none'}
        with self.assertRaisesRegex(ValueError,'visible|paint'):
            compiler.build_project(data,self.root/'hidden-limit',asset_root=self.root,geometry_policy='computed')
        self.assertFalse((self.root/'hidden-limit').exists())

    def test_computed_default_dot_and_explicit_no_arrow_are_actual_native_styles(self):
        data=author();data.pop('assets');data['pages']=[]
        for index,style in enumerate([None,{'stroke_dash':'dot','start_marker':'circle','end_marker':'circle'}, {'arrow':False}]):
            seq=deepcopy(author()['pages'][2]['layout']['children'][0]);seq['id']='sequence'+str(index)
            for child in seq['children']: child['id']+=str(index)
            seq.pop('connector_style')
            if style is not None:seq['connector_style']=style
            seq['surface']={'fill':'diagram_band'}
            data['pages'].append(page('diagram'+str(index),[seq]))
        folder=self.root/'styles';compiler.build_project(data,folder,geometry_policy='computed')
        output=self.root/'styles.pptx'
        ppt_runtime.check_project(folder,folder/'tokens.json')
        ppt_runtime.export_project(folder,output,folder/'tokens.json')
        ns=ppt_runtime.NS
        with ZipFile(output) as z:
            slides=[ET.fromstring(z.read('ppt/slides/slide'+str(i)+'.xml')) for i in range(1,4)]
        lines=[slide.find('.//p:cxnSp/p:spPr/a:ln',ns) for slide in slides]
        self.assertEqual(lines[0].find('a:tailEnd',ns).get('type'),'triangle')
        self.assertIsNone(lines[0].find('a:custDash',ns))
        self.assertEqual(lines[1].find('a:custDash/a:ds',ns).attrib,{'d':'100000','sp':'300000'})
        self.assertEqual(lines[1].find('a:headEnd',ns).get('type'),'oval')
        self.assertEqual(lines[1].find('a:tailEnd',ns).get('type'),'oval')
        self.assertIsNone(lines[2].find('a:tailEnd',ns))
        self.assertIn(classic_style('diagram')['weak_band_fill'][1:],
                      [n.get('val') for n in slides[0].findall('.//a:solidFill/a:srgbClr',ns)])

    def test_legacy_connector_defaults_and_internal_table_boundary(self):
        data=author();data.pop('assets');data['pages']=[{'id':'legacy','kind':'scene','elements':[
            {'id':'a','type':'shape','shape':'rect','fill':'primary','frame':[40,40,80,60]},
            {'id':'b','type':'shape','shape':'rect','fill':'accent','frame':[200,40,80,60]},
            {'id':'link','type':'connector','from':'a','to':'b','arrow':True}]}]
        folder=self.root/'legacy-connector';receipt=compiler.build_project(data,folder,geometry_policy='legacy-replay')
        svg=ET.fromstring((folder/receipt['pages'][0]['svg']).read_bytes())
        line=next(n for n in svg.iter() if n.get('id')=='link')
        tokens=json.loads((folder/'tokens.json').read_text(encoding='utf-8'))
        from presentation_svg import SceneRenderer
        from presentation_document import resolve_text,resolve_value
        renderer=SceneRenderer(data['pages'][0],tokens,None,resolve_text,resolve_value,{})
        self.assertEqual(line.get('stroke'),renderer.color('primary'))
        self.assertEqual(float(line.get('stroke-width')),2)
        data['pages'][0]['elements']=[{'id':'raw-table','type':'table','frame':[0,0,200,200],'table_payload':{}}]
        with self.assertRaisesRegex(ValueError,'internal'): validate_document(data)
        from presentation_library import library
        self.assertTrue(library(identifier='component.table')['executable'])
        with self.assertRaisesRegex(ValueError,'unknown library'): library(identifier='primitive.table')

    def test_new_transitive_dependency_identity_invalidates_registered_wireframe(self):
        request=json.loads((OWN/'assets/design-system/examples/wireframes.json').read_text(encoding='utf-8'))
        request['pages']=request['pages'][:1]
        data=lock_document(compose_wireframe_document(request,asset_root=self.root)[0])
        observed=compiler._compiler_identity();changed={**observed,'presentation_tables.py':'0'*64}
        with patch.object(compiler,'_compiler_identity',return_value=changed),self.assertRaisesRegex(ValueError,'dependenc|identity|registration'):
            compiler.build_project(data,self.root/'stale',geometry_policy='computed')
        self.assertFalse((self.root/'stale').exists())

    def test_actual_discovery_exposes_component_not_internal_table(self):
        result=self.cli('capabilities')
        self.assertEqual(result.returncode,0,result.stderr)
        capabilities=json.loads(result.stdout)
        self.assertIn('table',capabilities['components']['names'])
        self.assertNotIn('table',capabilities['scene_elements'])
        result=self.cli('library','--kind','primitive','--limit','100')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('primitive.table',[item['id'] for item in json.loads(result.stdout)['items']])
        from presentation_storybook import _builtin_records
        from report_ppt import DEFAULT_TEMPLATE
        records={item['id']:item for item in _builtin_records(DEFAULT_TEMPLATE)}
        self.assertNotIn('primitive.table',records)
        self.assertTrue(records['component.table']['executable'])
        self.assertIn('Classic',records['component.table']['style_scope'])

    def test_legacy_assets_without_opt_in_and_plain_path_still_compile(self):
        for assets in [None,[]]:
            data=author();data['pages']=data['pages'][:1];data['assets']=assets
            image=data['pages'][0]['layout']['children'][2]['element'];image.pop('asset_ref');image['path']='figure.svg'
            receipt=compiler.build_project(data,self.root/('legacy-none' if assets is None else 'legacy-list'),asset_root=self.root,geometry_policy='computed')
            self.assertEqual(receipt['visual_assets']['items'],[])


if __name__=='__main__': unittest.main()
