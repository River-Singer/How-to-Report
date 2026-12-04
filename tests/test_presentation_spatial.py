"""Finite spatial geometry, ray-depth oracle and protected text; no Office."""
from __future__ import annotations
import copy
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PROJECT/'skill-src/how-to-report/scripts'), str(PROJECT/'skill-src/shared/scripts')]
from presentation_spatial import SpatialError, arc, arc_bounds, lower_spatial, model_faces, project, ray_hits_sector, spatial_catalog, spatial_example, _cubic_bounds
from presentation_composition import component_catalog, expand_page
from presentation_document import resolve_text, resolve_value
from presentation_svg import SceneRenderer


def item():
    return dict(spatial_example(), id="stack", frame=[60, 100, 1160, 560])


def cubic_value(control, t):
    return (1-t)**3*control[0]+3*(1-t)**2*t*control[1]+3*(1-t)*t*t*control[2]+t**3*control[3]


def cubic_intersections(control, level):
    """Independent scalar root isolation at derivative knots, not path sampling."""
    p,q,r,s=control
    a,b,c=-p+3*q-3*r+s,2*(p-2*q+r),q-p
    cuts=[0.,1.]
    if abs(a)<1e-12:
        if abs(b)>1e-12 and 0<-c/b<1: cuts.append(-c/b)
    elif b*b-4*a*c>0:
        for t in ((-b-math.sqrt(b*b-4*a*c))/(2*a),(-b+math.sqrt(b*b-4*a*c))/(2*a)):
            if 0<t<1: cuts.append(t)
    cuts.sort(); roots=[]
    for lo,hi in zip(cuts,cuts[1:]):
        a0,a1=cubic_value(control,lo)-level,cubic_value(control,hi)-level
        if a0*a1>=0: continue  # oracle grid deliberately avoids boundary/tangent rays
        for _ in range(45):
            mid=(lo+hi)/2; value=cubic_value(control,mid)-level
            if a0*value<=0: hi=mid
            else: lo=mid; a0=value
        roots.append((lo+hi)/2)
    return roots


def cubic_top_contains(commands, x, y):
    """Winding of the actual cubic top, using horizontal-ray polynomial roots."""
    winding=0; cursor=start=None
    for op,points in commands:
        if op=='M': cursor=start=points[0]
        elif op=='C':
            controls=[cursor,*points]
            for t in cubic_intersections([p[1] for p in controls],y):
                if cubic_value([p[0] for p in controls],t)>x:
                    dy=3*((1-t)**2*(controls[1][1]-controls[0][1])+2*(1-t)*t*(controls[2][1]-controls[1][1])+t*t*(controls[3][1]-controls[2][1]))
                    winding+=1 if dy>0 else -1
            cursor=points[-1]
        else:
            end=start if op=='Z' else points[0]
            if (cursor[1]<y<end[1]) or (end[1]<y<cursor[1]):
                at=cursor[0]+(y-cursor[1])*(end[0]-cursor[0])/(end[1]-cursor[1])
                if at>x: winding+=1 if end[1]>cursor[1] else -1
            cursor=end
    return winding!=0


class SpatialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tokens = json.loads((PROJECT/'skill-src/how-to-report/assets/design-profiles/report-14pt.json').read_bytes())

    def lower(self, value=None, facts=None):
        return lower_spatial(value or item(), facts or {}, [1280, 720], self.tokens)

    def test_projection_independent_circle_oracle_and_depth(self):
        self.assertEqual(project((40, 0, 64), origin=(200, 180)), (240, 136))
        self.assertEqual(project((0, 40, 64), origin=(200, 180)), (160, 136))
        b = arc_bounds(40, 0, math.tau, 64)
        self.assertAlmostEqual(b[0], -40*math.sqrt(2))
        self.assertAlmostEqual(b[1], -64-40/math.sqrt(2))
        self.assertAlmostEqual(b[2], 80*math.sqrt(2))
        self.assertAlmostEqual(b[3], 80/math.sqrt(2))
        p, q = project((30, 5, 32)), project((30, 5, 24))
        self.assertEqual((q[0]-p[0], q[1]-p[1]), (0, 8))

    def test_actual_cubic_extrema_are_not_control_hull(self):
        b = _cubic_bounds([('M', [(0, 0)]), ('C', [(0, 100), (100, 100), (100, 0)])])
        self.assertEqual(b, [0, 0, 100, 75])
        for curve in arc(40, .1, 2.9, 0):
            self.assertAlmostEqual(math.hypot(*curve[0][:2]), 40)
            self.assertAlmostEqual(math.hypot(*curve[3][:2]), 40)

    def test_native_scene_is_faces_with_real_hole_not_white_overlay(self):
        source = item(); original = copy.deepcopy(source)
        result = self.lower(source); report = result['metadata']['spatial_report']
        self.assertEqual(source, original)
        self.assertEqual(report['layer_z'], [0, 32, 64])
        self.assertEqual(len([f for f in report['faces'] if f['role']=='top']), 9)
        for group in [c for c in result['children'] if c['type']=='group']:
            for face in group['children']:
                self.assertEqual(face['shape'], 'path')
                self.assertTrue(face['d'].endswith('Z'))
                self.assertEqual(face['d'].count('M'), 1)
                self.assertNotEqual(face['fill'], '#FFFFFF')
        for f in report['faces']:
            c, h = f['cubic_bounds'], f['control_hull']
            self.assertGreaterEqual(c[0]+1e-8, h[0]); self.assertGreaterEqual(c[1]+1e-8, h[1])
            self.assertLessEqual(c[0]+c[2], h[0]+h[2]+1e-8)
            self.assertLessEqual(c[1]+c[3], h[1]+h[3]+1e-8)
        # Top curves contain both nonzero radii, so no disk/white masking path.
        faces = model_faces(40, 20, 8, 24, source['layers'], math.radians(6))
        for f in [f for f in faces if f['role']=='top']:
            endpoints = [p for op, pts in f['commands'] for p in (pts[-1:] if op=='C' else pts)]
            radii = {round(math.hypot(p[0], p[1]), 5) for p in endpoints}
            self.assertEqual(radii, {20., 40.})

    def test_independent_ray_intersections_agree_with_visible_painter_order(self):
        # Rays use p=(u/2,-u/2,-v)+t*(1,1,1). Independently solve
        # plane/cylinder equations, then compare their nearest physical hits
        # against emitted visible faces. No use of implementation order keys.
        checked = 0
        for count in (2, 3, 4, 6):
            source = item()
            for l in source['layers']:
                l['segments'] = [{'id':f's{i}','label':str(i)} for i in range(count)]
            faces = model_faces(40, 20, 8, 24, source['layers'], math.radians(6))
            for u in [i*4.3+.19 for i in range(-13,14)]:
                for v in [i*3.7+.23 for i in range(-30,12)]:
                    hits=[]
                    for li, layer in enumerate(source['layers']):
                        z=li*32
                        for si in range(count):
                            a=si*math.tau/count+math.radians(3); b=(si+1)*math.tau/count-math.radians(3)
                            def add(t, role):
                                x,y=t+u/2,t-u/2; angle=math.atan2(y,x)%math.tau
                                if a+1e-6<angle<b-1e-6 and z-8+1e-6<t-v<z-1e-6:
                                    hits.append((t,layer['id'],f's{si}',role,angle))
                            for radius, role in ((40,'outer-wall'),(20,'inner-wall')):
                                disc=2*radius*radius-u*u
                                if disc>1e-6:
                                    for sign in (-1,1): add(sign*math.sqrt(disc)/2,role)
                            t=z+v; x,y=t+u/2,t-u/2; angle=math.atan2(y,x)%math.tau
                            if 400+1e-6<x*x+y*y<1600-1e-6 and a+1e-6<angle<b-1e-6:
                                hits.append((t,layer['id'],f's{si}','top',angle))
                            for angle, role in ((a,'cap-start'),(b,'cap-end')):
                                den=math.cos(angle)-math.sin(angle)
                                if abs(den)>1e-8:
                                    rho=u/den; t=rho*(math.cos(angle)+math.sin(angle))/2
                                    if 20+1e-6<rho<40-1e-6 and z-8+1e-6<t-v<z-1e-6:
                                        hits.append((t,layer['id'],f's{si}',role,angle))
                    if not hits: continue
                    nearest=max(hits)
                    drawn=[]
                    for hit in hits:
                        for index, face in enumerate(faces):
                            if (face['layer_id'],face['segment_id']) != hit[1:3]: continue
                            if face['role']==hit[3] or face['role'].startswith(hit[3]+'-'):
                                lo,hi=face['surface_domain']
                                if hit[3].endswith('wall') and not lo-1e-8<=hit[4]<=hi+1e-8: continue
                                drawn.append((index,hit))
                    self.assertTrue(drawn)
                    self.assertEqual(max(drawn)[1][1:4],nearest[1:4])
                    checked+=1
        self.assertGreater(checked, 1500)

    def test_labels_are_protected_measured_and_anchor_visibility_is_separate(self):
        report=self.lower()['metadata']['spatial_report']; g=report['geometry_area']; labels=report['labels']
        self.assertEqual(len(labels),9)
        self.assertTrue(any(len(l['anchor_candidates'])>1 for l in labels))
        for label in labels:
            x,y,w,h=label['frame']
            self.assertTrue(x+w<=g[0]-11.9 or x>=g[0]+g[2]+11.9)
            self.assertFalse(label['anchor_candidates'][-1]['occluders'])
            self.assertEqual(label['font_size'],self.tokens['font']['sizes']['body'])
            for other in labels:
                if other is label: continue
                ox,oy,ow,oh=other['frame']
                self.assertFalse(x<ox+ow and ox<x+w and y<oy+oh and oy<y+h)
                for p,q in zip(other['leader_points'],other['leader_points'][1:]):
                    from presentation_topology import _segment_hits_box
                    self.assertFalse(_segment_hits_box(p,q,label['frame']))

    def test_actual_cubic_surface_depth_and_anchor_membership(self):
        # Unlike the circular-cylinder oracle, intersect actual output cubics.
        # Include both front/back physical walls and both caps independently of
        # face culling, then compare nearest physical hit with final painter ID.
        checked=0
        for count,ratio,thickness in ((2,.15,.8),(3,.5,8),(4,.85,16),(5,.85,.8),(6,.15,16)):
            source=item(); source['layers']=source['layers'][:2]
            for layer in source['layers']:
                layer['segments']=[{'id':f's{i}','label':str(i)} for i in range(count)]
            faces=model_faces(40,40*ratio,thickness,24,source['layers'],math.radians(6))
            tops=[f for f in faces if f['role']=='top']
            for u in [i*7.1+.319 for i in range(-8,9)]:
                for v in [i*6.3+.217 for i in range(-13,9)]:
                    hits=[]
                    for face in tops:
                        z=face['z_top']; base=(face['layer_id'],face['segment_id'])
                        t=z+v; x,y=t+u/2,t-u/2
                        if cubic_top_contains(face['commands'],x,y): hits.append((t,*base,'top',0))
                        cursor=None; role='outer-wall'
                        for op,points in face['commands']:
                            if op=='M': cursor=points[0]
                            elif op=='L': cursor=points[0]; role='inner-wall'
                            elif op=='C':
                                controls=[cursor,*points]
                                for q in cubic_intersections([p[0]-p[1] for p in controls],u):
                                    cx,cy=[cubic_value([p[axis] for p in controls],q) for axis in (0,1)]
                                    t=(cx+cy)/2
                                    if z-thickness<t-v<z:
                                        hits.append((t,*base,role,math.atan2(cy,cx)%math.tau))
                                cursor=points[-1]
                        for angle,role in ((face['start'],'cap-start'),(face['end'],'cap-end')):
                            denominator=math.cos(angle)-math.sin(angle)
                            if abs(denominator)<1e-12: continue
                            rho=u/denominator; t=rho*(math.cos(angle)+math.sin(angle))/2
                            if 40*ratio<rho<40 and z-thickness<t-v<z: hits.append((t,*base,role,angle))
                    if not hits: continue
                    drawn=[]
                    for hit in hits:
                        for index,face in enumerate(faces):
                            if (face['layer_id'],face['segment_id'])!=hit[1:3]: continue
                            if face['role']==hit[3] or face['role'].startswith(hit[3]+'-'):
                                lo,hi=face['surface_domain']
                                if hit[3].endswith('wall') and not lo-1e-8<=hit[4]<=hi+1e-8: continue
                                drawn.append((index,hit))
                    self.assertTrue(drawn)
                    self.assertEqual(max(drawn)[1][1:4],max(hits)[1:4])
                    checked+=1
        self.assertGreater(checked,400)
        source=item(); source['inner_radius']=34; source['explosion_gap']=64
        result=self.lower(source); report=result['metadata']['spatial_report']
        tops={(f['layer_id'],f['segment_id']):f for f in model_faces(40,34,8,64,source['layers'],math.radians(6)) if f['role']=='top'}
        for label in report['labels']:
            anchor=label['model_anchor']; top=tops[(label['layer_id'],label['segment_id'])]
            self.assertTrue(cubic_top_contains(top['commands'],anchor[0],anchor[1]))

    def test_occluded_anchors_reject_and_ray_holes_remain_open(self):
        self.assertFalse(ray_hits_sector((0,0,0),40,20,0,math.pi,1,3))
        self.assertTrue(ray_hits_sector((30,0,0),40,20,0,math.pi,1,3))
        source=item(); source['explosion_gap']=0
        with self.assertRaises(SpatialError) as raised: self.lower(source)
        self.assertEqual(raised.exception.diagnostic['reason'],'anchor_occluded')

    def test_changed_layers_gap_and_labels_recalculate_without_input_edits(self):
        source=item(); old=self.lower(source)
        source['explosion_gap']=32; source['layers'].pop(1); source['layers'][0]['segments'][0]['label']='Changed text'
        original=copy.deepcopy(source); new=self.lower(source)
        self.assertEqual(source,original)
        report=new['metadata']['spatial_report']; self.assertEqual(report['layer_z'],[0,40])
        oldfaces={f['id']:f for f in old['metadata']['spatial_report']['faces']}
        self.assertTrue(all(f['id'] in oldfaces for f in report['faces']))
        self.assertNotEqual(report['scale'],old['metadata']['spatial_report']['scale'])

    def test_unsupported_schema_and_invalid_numbers_are_rejected(self):
        mutations=[('radius',True),('radius',float('nan')),('radius',0),('inner_radius',40),('thickness',20),('thickness',1e-200),
                   ('explosion_gap',-1),('angular_gap_degrees',0),('encoding','quantitative'),('projection','isometric'),('opacity',.5)]
        for key,value in mutations:
            source=item(); source[key]=value
            with self.subTest(key=key,value=value), self.assertRaises(TemplateInputError): self.lower(source)
        for extra in ({'value':3},{'matrix':[1,0,0,1]},{'id':'bad--id'}):
            source=item(); source['layers'][0]['segments'][0].update(extra)
            with self.assertRaises(SpatialError): self.lower(source)

    def test_capacity_does_not_shrink_or_drop_labels(self):
        source=item(); source['layers'][0]['segments'][0]['label']='必须保留的完整文字'*150
        with self.assertRaises(SpatialError): self.lower(source)
        source=item(); source['frame']=[0,0,150,100]
        with self.assertRaises(SpatialError): self.lower(source)

    def test_anchor_safe_annulus_covers_extreme_allowed_hole_ratios(self):
        for ratio in (.15,.85):
            source=item(); source['inner_radius']=40*ratio; source['explosion_gap']=64
            report=self.lower(source)['metadata']['spatial_report']; enclosure=report['curve_enclosure']
            self.assertLess(enclosure['anchor_inner_limit'],enclosure['anchor_outer_limit'])
            for label in report['labels']:
                radius=math.hypot(*label['model_anchor'][:2])
                self.assertGreater(radius,enclosure['anchor_inner_limit'])
                self.assertLess(radius,enclosure['anchor_outer_limit'])
                self.assertGreater(label['anchor_candidates'][-1]['actual_top_radial_margin'],0)
        source=item(); source['inner_radius']=39.9
        with self.assertRaises(SpatialError): self.lower(source)

    def test_mixed_sector_counts_and_angle_boundaries_keep_actual_cubic_anchors(self):
        # Each layer may have a different segmentation. Check both angle and
        # radial domain endpoints against the actual cubic winding, not an
        # ideal circle or the visibility helper's own declared margin.
        checked=0
        for counts in ((2,6),(5,3,4),(6,2,5,3)):
            for angle in (2,20):
                for ratio in (.15,.85):
                    with self.subTest(counts=counts,angle=angle,ratio=ratio):
                        source=item()
                        source.update(inner_radius=40*ratio, explosion_gap=160, angular_gap_degrees=angle)
                        source['layers']=[{'id':f'l{i}','segments':[{'id':f's{j}','label':f'{i}/{j}'}
                                          for j in range(count)]} for i,count in enumerate(counts)]
                        original=copy.deepcopy(source)
                        report=self.lower(source)['metadata']['spatial_report']
                        self.assertEqual(source,original)
                        self.assertEqual(len(report['labels']),sum(counts))
                        tops={(f['layer_id'],f['segment_id']):f for f in
                              model_faces(40,40*ratio,8,160,source['layers'],math.radians(angle)) if f['role']=='top'}
                        for label in report['labels']:
                            top=tops[(label['layer_id'],label['segment_id'])]
                            self.assertTrue(cubic_top_contains(top['commands'],*label['model_anchor'][:2]))
                            checked+=1
        self.assertEqual(checked,144)
        for key,value in (('angular_gap_degrees',1.99),('angular_gap_degrees',20.01),('explosion_gap',160.01)):
            source=item(); source[key]=value
            with self.subTest(key=key,value=value), self.assertRaises(SpatialError): self.lower(source)

    def test_computed_leaf_receives_solver_frame_and_fact_label_survives(self):
        from presentation_layout import lower_layout_page
        from presentation_document import evaluate_facts
        element=spatial_example(); element['layers'][0]['segments'][0]['label']={'ref':'name'}
        page={'id':'computed','kind':'layout','layout_version':'0.1','title':'Computed','layout':{'id':'body','type':'column','padding':24,
              'children':[{'id':'layers','type':'leaf','height':560,'element':element}]}}
        before=copy.deepcopy(page); facts=evaluate_facts({'facts':{'name':{'value':'完整标签'}}})
        lowered,trace=lower_layout_page(page,facts,[1280,720],self.tokens)
        expanded=expand_page(lowered,facts,[1280,720],self.tokens)
        self.assertEqual(page,before)
        self.assertNotIn('frame',element)
        group=expanded['elements'][0]; self.assertEqual(group['metadata']['component_frame'],[24,24,1232,560])
        labels=[c for c in group['children'] if c['type']=='text']
        self.assertTrue(any(c['text']=={'ref':'name'} for c in labels))
        self.assertTrue(trace['nodes'])

    def test_discovery_expansion_and_svg_render_share_the_component_contract(self):
        contract=component_catalog('exploded-layers',self.tokens)
        self.assertEqual(contract,spatial_catalog())
        page={'id':'p','title':'Example','elements':[item()]}; before=copy.deepcopy(page)
        lowered=expand_page(page,{},[1280,720],self.tokens)
        self.assertEqual(before,page)
        rendered=SceneRenderer(lowered,self.tokens,None,resolve_text,resolve_value,{}).render()
        self.assertTrue(rendered)

    def test_geometry_bytes_invalidate_compiler_and_registration_identity(self):
        import presentation_compiler as compiler
        from presentation_registration import _IdentityScope
        scripts=PROJECT/'skill-src/how-to-report/scripts'
        shared=PROJECT/'skill-src/shared/scripts'
        names=compiler._compiler_identity()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in names:
                source=scripts/name if (scripts/name).exists() else shared/name
                (root/name).write_bytes(source.read_bytes())
            with patch.object(compiler, '__file__', str(root/'presentation_compiler.py')):
                first=compiler._compiler_identity()
                registered=_IdentityScope(root,template_hash='fixed-template').identity('grid','grid.G01')
                helper=root/'presentation_spatial.py'
                helper.write_bytes(helper.read_bytes()+b'\n# temporary byte-change identity probe\n')
                second=compiler._compiler_identity()
                changed=_IdentityScope(root,template_hash='fixed-template').identity('grid','grid.G01')
            self.assertNotEqual(first['presentation_spatial.py'],second['presentation_spatial.py'])
            self.assertEqual({k:v for k,v in first.items() if k!='presentation_spatial.py'},
                             {k:v for k,v in second.items() if k!='presentation_spatial.py'})
            self.assertNotEqual(registered['sha256'],changed['sha256'])


from report_ppt import TemplateInputError
if __name__=='__main__': unittest.main()
