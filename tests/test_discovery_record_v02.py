"""Real file-state contracts for optional record 0.2; no model evaluations."""
from copy import deepcopy
import json
import subprocess
import sys
import unittest

import test_discovery_graph as graph_tests
import test_discovery_state as state_tests

ref = graph_tests.ref


class RecordV02Tests(unittest.TestCase):
    setUp = state_tests.DiscoveryStateTests.setUp
    inspect = state_tests.DiscoveryStateTests.inspect
    commit = state_tests.DiscoveryStateTests.commit
    read = state_tests.DiscoveryStateTests.read
    bytes = state_tests.DiscoveryStateTests.bytes
    semantic = graph_tests.DiscoveryGraphTests.semantic
    graph = graph_tests.DiscoveryGraphTests.graph

    def proposal(self):
        value = graph_tests.DiscoveryGraphTests.proposal(self)
        value['sources'] = [{**ref('s'), 'file': str(self.source)}]
        backing = {**ref('backing'), 'kind': 'finding', 'text': 'Bounded warrant source',
                   'uses': [ref('s')]}
        value['nodes'].append(backing)
        value['owned_ids'].append('backing')
        value['bd']['change']['changed_refs'].append(ref('backing'))
        arg = next(n for n in value['nodes'] if n['id'] == 'arg')
        arg['uses'].append(ref('backing'))
        arg['record'].update(version='0.2', argumentation={
            'scheme_id': 'causal-mechanism', 'backing_refs': [ref('backing')],
            'qualifier': 'Only within the observed conditions',
            'critical_questions': ['Could another mechanism explain the result?']})
        obligation = next(n for n in value['nodes'] if n['id'] == 'next')
        obligation['record'] = {'version': '0.2', 'scope': 'The conditional claim c@1 only',
                               'input_refs': [ref('b')],
                               'proof_obligation': {'type': 'causal', 'materiality': 'critical',
                                                    'blocking': True, 'success_condition': 'Distinguishing evidence for B'},
                               'inquiry': {'question': 'What supports B?', 'purpose': 'Distinguish candidate mechanisms',
                                           'status': 'issued', 'priority': 'high', 'owner': 'Process owner',
                                           'evidence_requirements': ['Dated observation with conditions']}}
        return value

    def cli(self, script, *args, code=0):
        command = [sys.executable, '-X', 'utf8', '-B', '-I', str(self.package / 'scripts' / script),
                   *map(str, args)]
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stdout + result.stderr)
        return result

    def cli_commit(self, proposal, code=0):
        state = self.inspect()
        path = self.root / 'proposal-v02.json'
        path.write_text(json.dumps(proposal, ensure_ascii=False), encoding='utf-8')
        return self.cli('discovery_state.py', 'commit', self.run, '--proposal', path,
                        '--expect-run-sha256', state['run_record_sha256'],
                        '--expect-inputs-sha256', state['inputs_sha256'], code=code)

    def directories(self):
        return sorted(str(p.relative_to(self.run)) for p in self.run.rglob('*') if p.is_dir())

    def test_real_relocated_cli_commit_view_context_and_export(self):
        proposal = graph_tests.DiscoveryGraphTests.route_proposal(self)
        self.assertTrue(json.loads(self.cli_commit(proposal).stdout)['committed'])
        self.assertTrue(json.loads(self.cli('validate_run.py', self.run).stdout)['valid'])
        status = json.loads(self.cli('discovery_state.py', 'inspect', self.run).stdout)
        self.assertEqual(status['bd']['checkpoint'], 2)
        self.assertEqual(status['scope'], 'structure_and_recorded_bytes_only')
        before = self.bytes()
        self.cli('discovery_state.py', 'view', self.run)
        self.assertEqual(before, self.bytes())
        functions, graph = self.graph()
        route = functions['route_projection'](graph)
        self.assertEqual(len(route['objects']), 4)
        self.assertNotIn(('next', 1), route['objects'])
        self.assertIn(('backing', 1), graph['objects'])
        self.assertIn((('backing', 1), ('arg', 1), '推导根据的支撑', 'semantic'), graph['edges'])
        affected = json.loads(self.cli('validate_run.py', self.run, '--changed', 'backing@1').stdout)['affected']
        self.assertIn(ref('arg'), affected)
        self.assertIn(ref('c'), affected)
        html = (self.run / 'discovery-ledger.html').read_text(encoding='utf-8')
        for content in ('证明义务', '调查问题', 'What supports B?', '关键质疑', '声明阻塞相关判断'):
            self.assertIn(content, html)
        # The actual context CLI retains chosen records. It does not silently expand all evidence.
        knowledge = self.package / 'knowledge' / 'business-discovery'
        knowledge.mkdir(parents=True)
        (knowledge / 'catalog.json').write_text(json.dumps({'version': '0.1', 'entries': []}), encoding='utf-8')
        context = json.loads(self.cli('discovery_context.py', 'context', self.run, '--ref', 'arg@1').stdout)
        records = context['current_state']['records']
        arg = next(n for n in records if n['id'] == 'arg')
        self.assertEqual(arg['record']['argumentation']['backing_refs'], [ref('backing')])
        output = self.root / 'portable'
        export = json.loads(self.cli('discovery_state.py', 'export', self.run, '--output', output).stdout)
        self.assertFalse(export['history_included'])
        self.assertTrue(json.loads(self.cli('validate_run.py', output).stdout)['valid'])
        self.cli('discovery_state.py', 'view', output)
        carried = self.helper.Snapshot(output)
        self.assertEqual(carried.semantic['nodes'], self.semantic()['nodes'])
        self.assertEqual((output / carried.run['sources'][0]['ref']).read_bytes(), self.source.read_bytes())
        self.assertEqual(self.read()['checks'], [])

    def test_malformed_new_fields_are_rejected_before_checkpoint_or_view_writes(self):
        base = self.proposal()
        variants = []
        for version in ([], {}, None, True, 2, '0.3'):
            variants.append(('next', ('version',), version))
        for question in (None, 42, [], {}, '', '  '):
            variants.append(('next', ('inquiry', 'question'), question))
        for field in ('question', 'purpose', 'status', 'priority', 'owner', 'evidence_requirements'):
            for value in (None, 3, {}, ['']):
                variants.append(('next', ('inquiry', field), value))
        for field in ('type', 'materiality', 'success_condition', 'blocking'):
            for value in (None, 1, [], {}):
                variants.append(('next', ('proof_obligation', field), value))
        for field in ('scheme_id', 'qualifier', 'critical_questions', 'backing_refs'):
            for value in (None, 4, {}, ['']):
                variants.append(('arg', ('argumentation', field), value))
        before = self.bytes()
        before_directories = self.directories()
        for identity, path, value in variants:
            with self.subTest(identity=identity, path=path, value=value):
                proposal = deepcopy(base)
                record = next(n for n in proposal['nodes'] if n['id'] == identity)['record']
                for part in path[:-1]:
                    record = record[part]
                record[path[-1]] = value
                result = self.cli_commit(proposal, code=1)
                self.assertIn('record', result.stdout + result.stderr)
                self.assertEqual(before, self.bytes())
                self.assertEqual(before_directories, self.directories())

    def test_invalid_extension_shapes_roles_and_exact_backing_references(self):
        def nodes(p):
            return {n['id']: n for n in p['nodes']}
        changes = [
            lambda n: n['next']['record']['inquiry'].update(subject_refs=[ref('b')]),
            lambda n: n['next']['record']['inquiry'].update(subject_refs=[ref('c', 2)]),
            lambda n: n['next']['record']['inquiry'].update(response_refs=[]),
            lambda n: n['next']['record']['inquiry'].update(response_refs=[ref('next')]),
            lambda n: n['next']['record'].update(version='0.1'),
            lambda n: n['next']['record'].update(inquiry=[]),
            lambda n: n['next']['record']['inquiry'].update(unknown='x'),
            lambda n: n['next']['record']['inquiry'].pop('purpose'),
            lambda n: n['next']['record']['proof_obligation'].pop('success_condition'),
            lambda n: n['next']['record']['proof_obligation'].update(unknown='x'),
            lambda n: n['next']['record'].update(proof_obligation=None),
            lambda n: n['next'].update(kind='claim'),
            lambda n: n['arg']['record'].pop('warrant'),
            lambda n: n['arg']['record'].update(argumentation=[]),
            lambda n: n['arg']['record']['argumentation'].pop('critical_questions'),
            lambda n: n['arg']['record']['argumentation'].update(unknown='x'),
            lambda n: n['arg']['record']['argumentation'].update(backing_refs=[ref('backing'), ref('backing')]),
            lambda n: n['arg']['record']['argumentation'].update(backing_refs=[ref('arg')]),
            lambda n: n['arg']['record']['argumentation'].update(backing_refs=[ref('backing', 2)]),
            lambda n: n['arg']['record']['argumentation'].update(backing_refs=[{'id': 'backing', 'revision': True}]),
            lambda n: n['arg']['uses'].remove(ref('backing')),
        ]
        before = self.bytes()
        before_directories = self.directories()
        for change in changes:
            proposal = self.proposal()
            change(nodes(proposal))
            self.cli_commit(proposal, code=1)
            self.assertEqual(before, self.bytes())
            self.assertEqual(before_directories, self.directories())
        proposal = self.proposal()
        arg = nodes(proposal)['arg']
        arg['record']['argumentation']['backing_refs'] = [ref('missing')]
        arg['uses'].append(ref('missing'))
        self.assertIn('unknown exact object version', self.cli_commit(proposal, code=1).stderr)
        self.assertEqual(before, self.bytes())
        self.assertEqual(before_directories, self.directories())

    def test_answer_changes_investment_scope_while_old_claim_and_unrelated_work_survive(self):
        first = self.proposal()
        nodes = {n['id']: n for n in first['nodes']}
        nodes['c']['text'] = 'Investment in full deployment would save labor in all units.'
        nodes['next']['record']['inquiry'].update(subject_refs=[ref('c')])
        nodes['next']['uses'].append(ref('c'))
        self.cli_commit(first)

        reply = self.root / 'unit-reply.txt'
        reply.write_text('Only unit A redeployed the saved time. Unit B repeated the checks.', encoding='utf-8')
        answer = deepcopy(nodes['next'])
        answer.update(revision=2, uses=[*answer['uses'], ref('unit-reply')])
        answer['record'].update(outcome='Rework in unit B leaves its benefit unknown.', counter_refs=[ref('unit-reply')])
        answer['record']['inquiry'].update(status='evidence_pending', response_refs=[{**ref('unit-reply'), 'locator':'Unit B'}])
        revised = {**ref('c', 2), 'kind':'claim', 'text':'A pilot in unit A is supported. Expansion requires rework evidence.',
                   'uses':[ref('next', 2)], 'record':{'version':'0.1', 'revision_reason':'Unit B repeats the checks.'}}
        update = {'owned_ids':first['owned_ids'], 'nodes':[answer, revised],
                  'sources':[{**ref('unit-reply'), 'file':str(reply)}],
                  'bd':{**first['bd'], 'focus_refs':[ref('c', 2)], 'next_refs':[ref('next', 2)],
                        'change':{'reason':'Narrow the investment scope.', 'changed_refs':[ref('next', 2), ref('c', 2)]}}}
        self.cli_commit(update)
        before = self.bytes()
        def review(target):
            return json.loads(self.cli('discovery_review.py', self.run, '--ref', target, '--format', 'json').stdout)
        older = review('c@1')
        self.assertEqual(older['selection']['incoming_inquiry_refs'], ['next@1', 'next@2'])
        self.assertNotIn('c@2', older['selection']['included_refs'])
        current = review('c@2')
        self.assertIn('unit-reply@1', current['selection']['included_refs'])
        self.assertNotIn('next@2', review('backing@1')['selection']['included_refs'])
        rendered = self.cli('discovery_review.py', self.run, '--ref', 'c@2').stdout
        for needle in ('Unit B', 'evidence_pending', '反证与异议', 'Expansion requires rework'):
            self.assertIn(needle, rendered)
        self.assertEqual(before, self.bytes())

    def test_all_inquiry_statuses_are_declarations_not_evidence_promotion(self):
        proposal = self.proposal()
        argumentation = next(n for n in proposal['nodes'] if n['id'] == 'arg')['record']['argumentation']
        argumentation['critical_questions'] = []
        argumentation['backing_refs'] = []
        self.commit(proposal)
        previous = next(n for n in self.semantic()['nodes'] if n['id'] == 'next')
        for revision, status in enumerate(('identified', 'answered', 'evidence_pending', 'resolved', 'unavailable', 'waived'), 2):
            node = deepcopy(previous)
            node['revision'] = revision
            node['record']['inquiry']['status'] = status
            # Empty lists express no recorded requirements/questions; do not invent a minimum count.
            node['record']['inquiry']['evidence_requirements'] = []
            proposal = {'owned_ids': self.semantic()['bd']['owned_ids'], 'sources': [], 'nodes': [node],
                        'bd': {'context_ref': ref('bd-context'), 'focus_refs': [ref('c')],
                               'next_refs': [ref('next', revision)],
                               'change': {'reason': 'Synthetic declared status ' + status,
                                          'changed_refs': [ref('next', revision)]}}}
            self.commit(proposal)
            self.assertEqual(self.read()['checks'], [])
            self.assertEqual(self.read()['work_status'], 'in_progress')
            self.assertNotIn('status', node)
        history = self.helper.history(self.helper.Snapshot(self.run))
        self.assertTrue(history['complete'])
        self.assertEqual(len(history['entries']), 8)

    def test_extensions_are_independently_optional_in_real_commits(self):
        extensions = ('proof_obligation', 'inquiry', 'argumentation')
        for retained in (None, *extensions):
            with self.subTest(retained=retained):
                self.run = self.root / ('optional-' + str(retained))
                self.helper.init(self.run, 'synthetic', 'Optional record extension boundary')
                proposal = self.proposal()
                for node in proposal['nodes']:
                    record = node.get('record')
                    if record is not None:
                        record['version'] = '0.2'
                        for field in extensions:
                            if field != retained:
                                record.pop(field, None)
                self.cli_commit(proposal)
                self.assertTrue(json.loads(self.cli('validate_run.py', self.run).stdout)['valid'])
                for proposed in proposal['nodes']:
                    stored = next(n for n in self.semantic()['nodes'] if n['id'] == proposed['id'])
                    self.assertEqual(stored, proposed)
                self.assertEqual(self.read()['checks'], [])
                self.assertNotIn('version_state', self.read())

    def test_backing_reference_member_types_reject_without_writes_and_locator_round_trips(self):
        invalid = [
            {'id': [], 'revision': 1},
            {'id': {}, 'revision': 1},
            {'id': 'backing', 'revision': []},
            {'id': 'backing', 'revision': {}},
            {**ref('backing'), 'locator': []},
            {**ref('backing'), 'locator': None},
            {**ref('backing'), 'locator': ''},
            {**ref('backing'), 'extra': 'not in the exact-reference contract'},
        ]
        before, directories = self.bytes(), self.directories()
        for backing in invalid:
            with self.subTest(backing=backing):
                proposal = self.proposal()
                arg = next(n for n in proposal['nodes'] if n['id'] == 'arg')
                arg['record']['argumentation']['backing_refs'] = [backing]
                result = self.cli_commit(proposal, code=1)
                self.assertIn('argumentation.backing_refs', result.stdout + result.stderr)
                self.assertEqual(before, self.bytes())
                self.assertEqual(directories, self.directories())
        proposal = self.proposal()
        backing = {**ref('backing'), 'locator': '附件 §1 <scope>'}
        next(n for n in proposal['nodes'] if n['id'] == 'arg')['record']['argumentation']['backing_refs'] = [backing]
        self.cli_commit(proposal)
        stored = next(n for n in self.semantic()['nodes'] if n['id'] == 'arg')
        self.assertEqual(stored['record']['argumentation']['backing_refs'], [backing])
        self.assertIn(('backing', 1), self.graph()[1]['objects'])

    def test_exact_backing_revision_update_preserves_old_record_and_checkpoint(self):
        self.commit()
        snapshot = self.helper.Snapshot(self.run)
        old = deepcopy(snapshot.semantic)
        original_bytes = (self.run / snapshot.run['semantic_ref']).read_bytes()
        by_id = {n['id']: deepcopy(n) for n in old['nodes']}
        for identity in ('backing', 'arg', 'c'):
            by_id[identity]['revision'] = 2
        by_id['backing']['text'] = 'Revised applicability of the warrant'
        by_id['arg']['uses'][-1] = ref('backing', 2)
        by_id['arg']['record']['argumentation']['backing_refs'] = [ref('backing', 2)]
        by_id['arg']['record']['conclusion_ref'] = ref('c', 2)
        by_id['c']['uses'] = [ref('arg', 2)]
        changed = [by_id[k] for k in ('backing', 'arg', 'c')]
        proposal = {'owned_ids': old['bd']['owned_ids'], 'sources': [], 'nodes': changed,
                    'bd': {'context_ref': ref('bd-context'), 'focus_refs': [ref('c'), ref('c', 2)],
                           'next_refs': [ref('next')], 'change': {'reason': 'Evidence changes scope',
                           'changed_refs': [ref(n['id'], 2) for n in changed]}}}
        self.commit(proposal)
        self.assertEqual((self.run / snapshot.run['semantic_ref']).read_bytes(), original_bytes)
        functions, graph = self.graph()
        self.assertIn(('backing', 1), graph['objects'])
        self.assertIn(('backing', 2), graph['objects'])
        self.assertEqual(graph['objects'][('arg', 1)], next(n for n in old['nodes'] if n['id'] == 'arg'))
        self.assertTrue(self.helper.history(self.helper.Snapshot(self.run))['complete'])

    def test_extensions_are_escaped_in_generated_html_and_markdown(self):
        proposal = self.proposal()
        hostile = '<script>alert("q")</script> & `</pre>'
        for node in proposal['nodes']:
            record = node.get('record', {})
            for section in ('proof_obligation', 'inquiry', 'argumentation'):
                for field, value in record.get(section, {}).items():
                    if field in ('success_condition', 'question', 'purpose', 'owner', 'scheme_id', 'qualifier'):
                        record[section][field] = hostile
                    if field in ('evidence_requirements', 'critical_questions'):
                        record[section][field] = [hostile]
        self.commit(proposal)
        for filename in ('discovery-ledger.html', 'discovery-ledger.md'):
            rendered = (self.run / filename).read_text(encoding='utf-8')
            self.assertNotIn(hostile, rendered)
            self.assertNotIn('<script>', rendered)
            self.assertIn('&lt;script&gt;', rendered)

    def test_legacy_record_and_nodes_remain_valid_without_migration(self):
        self.commit(graph_tests.DiscoveryGraphTests.proposal(self))
        self.assertEqual(next(n for n in self.semantic()['nodes'] if n['id'] == 'arg')['record']['version'], '0.1')
        self.assertEqual(self.read()['contract_version'], '0.1')
        self.assertEqual(self.semantic()['bd']['version'], '0.1')
        self.assertTrue(json.loads(self.cli('validate_run.py', self.run).stdout)['valid'])

    def test_legacy_record_upgrades_by_append_not_rewriting_old_semantic(self):
        old_proposal = self.proposal()
        for node in old_proposal['nodes']:
            if 'record' in node:
                node['record']['version'] = '0.1'
                for field in ('proof_obligation', 'inquiry', 'argumentation'):
                    node['record'].pop(field, None)
        self.commit(old_proposal)
        previous = self.helper.Snapshot(self.run)
        previous_bytes = previous.semantic_path.read_bytes()
        fresh = {n['id']: n for n in self.proposal()['nodes']}
        for identity in ('arg', 'c', 'next'):
            fresh[identity]['revision'] = 2
        fresh['arg']['record']['conclusion_ref'] = ref('c', 2)
        fresh['c']['uses'] = [ref('arg', 2)]
        changes = [fresh[k] for k in ('arg', 'c', 'next')]
        proposal = {'owned_ids': previous.semantic['bd']['owned_ids'], 'sources': [], 'nodes': changes,
                    'bd': {'context_ref': ref('bd-context'), 'focus_refs': [ref('c', 2)],
                           'next_refs': [ref('next', 2)], 'change': {'reason': 'Explicit record upgrade',
                           'changed_refs': [ref(n['id'], 2) for n in changes]}}}
        self.cli_commit(proposal)
        self.assertEqual(previous.semantic_path.read_bytes(), previous_bytes)
        versions = {(n['id'], n['revision']): n.get('record', {}).get('version') for n in self.semantic()['nodes']}
        self.assertEqual(versions[('arg', 1)], '0.1')
        self.assertEqual(versions[('arg', 2)], '0.2')
        self.assertEqual(self.read()['checks'], [])

    def test_corrupt_existing_record_returns_validator_json_without_mutation(self):
        self.commit()
        path = self.run / self.read()['semantic_ref']
        semantic = self.semantic()
        for record in ({'version': []}, {'version': {}},
                       {'version': '0.2', 'inquiry': {'question': None, 'purpose': 'Test',
                                                    'status': 'issued', 'priority': 'high'}}):
            damaged = deepcopy(semantic)
            next(n for n in damaged['nodes'] if n['id'] == 'next')['record'] = record
            path.write_text(json.dumps(damaged), encoding='utf-8')
            before = self.bytes()
            result = json.loads(self.cli('validate_run.py', self.run, code=1).stdout)
            self.assertFalse(result['valid'])
            self.assertTrue(any('record' in error for error in result['errors']))
            self.cli('discovery_state.py', 'inspect', self.run, code=1)
            self.assertEqual(before, self.bytes())


if __name__ == '__main__':
    unittest.main()
