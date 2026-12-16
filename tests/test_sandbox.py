from contextlib import chdir
import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

LAUNCHER = str(Path(__file__).resolve().parents[1] / 'pi-sbx')


def load(home):
    with patch.object(Path, 'home', return_value=home):
        return runpy.run_path(LAUNCHER)


# Public defaults must work independently of the developer's host policies.
with tempfile.TemporaryDirectory() as clean_home:
    s = load(Path(clean_home))


class Harness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.project = self.root / 'work'
        self.project.mkdir()

    def test_network_is_closed_by_default(self):
        for bad in ({'default': 'allow'}, {'ports': [80, 443]},
                    {'allow': {'web': ['registry.npmjs.org', '*.example.com']}},
                    {'allow': {'web': ['registry.npmjs.org', 'a.com,evil.com']}}):
            with self.assertRaises(ValueError):
                s['allowlist']({**s['NET'], **bad})

    def test_reference_precedence(self):
        refs = s['references']
        self.assertEqual(refs({'github': 'op://a/b/c'}, {'OP_GITHUB': 'op://d/e/f'}),
                         {'github': 'op://d/e/f'})
        self.assertEqual(refs({'github': 'op://a/b/c'}, {}), {'github': 'op://a/b/c'})
        self.assertEqual(refs({}, {'SBX_GITHUB': 'placeholder', 'OP_GITHUB_REF': 'op://old/item/key'}), {})
        for defaults, env in [({'github': 'literal'}, {}), ({}, {'OP_GITHUB': 'literal'})]:
            with self.subTest(defaults=defaults, env=env), self.assertRaises(ValueError):
                refs(defaults, env)

    def test_config_not_relative_to_workspace(self):
        config = self.project / 'config'
        config.mkdir()
        (config / 'network.yaml').write_text('default: allow')
        with chdir(self.project):
            self.assertEqual(s['policy']('network', 'default ports allow'), s['NET'])
        with self.assertRaises(ValueError):
            s['workspace'](s['ROOT'] / 'config')

    def test_host_overrides(self):
        self.assertIsNone(s['BUNDLE'])
        self.assertIn('/etc/ssl/certs/ca-certificates.crt', s['ENV'])
        self.assertEqual(s['MODEL_IDS'], set())
        local = self.root / '.config/pi-sbx'
        local.mkdir(mode=0o700, parents=True)
        for name, changes in [('network', {'allow': {**s['NET']['allow'], 'mcp': ['tools.example.org']}}),
                              ('mcp', {'servers': {**s['SERVERS'], 'tools': 'tools.example.org'}}),
                              ('providers', {'preferred_model': 'test-model'}),
                              ('certificates', {'directory': '/opt/example', 'bundle': 'ca.pem', 'include': 'env.sh'})]:
            file = name + '.yaml'
            policy = s['yaml'].safe_load((s['ROOT'] / 'config' / file).read_text())
            (local / file).write_text(s['yaml'].safe_dump(policy | changes))
        app = load(self.root)
        self.assertEqual(app['SECRET_HOSTS']['tools'], 'tools.example.org')
        self.assertEqual(app['PROVIDERS']['preferred_model'], 'test-model')
        self.assertIn('source /opt/example/env.sh', app['BOOT'])
        self.assertIn('CERT_FILE=/opt/example/ca.pem', app['ENV'])
        with self.assertRaises(ValueError):
            app['workspace'](local)
        (local / 'network.yaml').write_text('default: allow')
        with self.assertRaises(ValueError):
            load(self.root)
        (local / 'network.yaml').chmod(0o666)
        with self.assertRaisesRegex(ValueError, 'not writable'):
            load(self.root)

    def test_mount(self):
        workspace = s['workspace']
        self.assertEqual(workspace(self.project), str(self.project))
        with self.assertRaises(ValueError):
            workspace(Path.home())
        link = self.project / 'link'
        link.symlink_to(self.root / 'external')
        with self.assertRaises(ValueError):
            workspace(self.project)
        link.unlink()
        outside = self.root / 'outside'
        outside.touch()
        link.hardlink_to(outside)
        with self.assertRaises(ValueError):
            workspace(self.project)

    def test_only_selected_servers_and_safe_fields(self):
        entries = {k: {'url': 'https://' + h + '/mcp', 'headers': {'Authorization': 'private'},
                       'command': 'private'} for k, h in s['SERVERS'].items()}
        entries['other'] = {'command': 'private'}
        mcp = self.root / 'mcp.json'
        mcp.write_text(json.dumps({'mcpServers': entries}))
        model = {'id': 'test-model', 'api': 'openai-responses', 'baseUrl': 'private', 'headers': {'x': 'private'}}
        (self.root / 'models.json').write_text(json.dumps({'providers': {'github-copilot': {'models': [model]}}}))
        with patch.dict(s['config'].__globals__, MODEL_IDS={'test-model'}):
            files = s['config'](self.root, {'github': 'op://private/item/token'})
        self.assertIn('test-model', json.dumps(files))
        self.assertNotIn('private', json.dumps(files))
        servers = files['mcp.json']['mcpServers']
        self.assertEqual(set(servers), set(s['SERVERS']) | {'web_search'})
        self.assertEqual(servers['github']['headers']['Authorization'], 'Bearer ${SBX_GITHUB}')
        entries['github']['url'] = 'https://api.githubcopilot.com.invalid/mcp'
        mcp.write_text(json.dumps({'mcpServers': entries}))
        with self.assertRaises(ValueError):
            s['config'](self.root, {'github': 'op://private/item/token'})

    def test_optional_mcp(self):
        config = s['config']
        files = config(self.root, {'new_relic': 'op://vault/item/key'})
        self.assertEqual(set(files['mcp.json']['mcpServers']), {'github', 'web_search'})
        with self.assertRaisesRegex(ValueError, 'mcpServers.github.url'):
            config(self.root, {'github': 'op://vault/item/key'})

    def test_host_aws_gateway(self):
        gateway = s['aws_gateway']
        calls = []
        files = {'mcp.json': {'mcpServers': {}}}
        with patch.dict(gateway.__wrapped__.__globals__, sbx=lambda *a: calls.append(a)), \
                patch('shutil.which', return_value='/bin/uvx'):
            with self.assertRaises(ValueError):
                with gateway('pi-test', 'dev,--skip-auth', files):
                    self.fail()
            with self.assertRaises(RuntimeError):
                with gateway('pi-test', 'dev', files):
                    s['create_sandbox']('pi-test', '/work', 'placeholder', {}, aws=True)
                    raise RuntimeError('launch failed')
        add, create, cleanup = calls
        self.assertEqual(add[:3], ('mcp', 'add', 'pi-test'))
        self.assertIn('--profile,dev,', add[-1])
        self.assertNotIn('--read-only', add[-1])
        self.assertEqual(create[create.index('--static-mcp') + 1], 'pi-test')
        self.assertNotIn('dev', json.dumps(files))
        self.assertEqual(files['mcp.json']['mcpServers']['aws-mcp']['url'],
                         'http://mcp-gateway.docker.internal/mcp')
        self.assertEqual(cleanup, ('mcp', 'rm', '--force', 'pi-test'))

    def test_aws_profile_selection(self):
        parse = s['parse_args']
        with patch.dict('os.environ', {}, clear=True):
            self.assertEqual(parse(['--aws']).aws_profile, 'default')
        with patch.dict('os.environ', {'AWS_DEFAULT_PROFILE': 'team'}, clear=True):
            self.assertEqual(parse(['--aws']).aws_profile, 'team')
        with patch.dict('os.environ', {'AWS_PROFILE': 'dev', 'AWS_DEFAULT_PROFILE': 'team'}):
            self.assertIsNone(parse([]).aws_profile)
            self.assertEqual(parse(['--aws']).aws_profile, 'dev')
            self.assertEqual(parse(['--aws-profile', 'other']).aws_profile, 'other')
            self.assertEqual(parse(['--aws-profile', 'other', '--aws-api']).aws_profile, 'other')

    def test_launch_pi_and_cleanup(self):
        main = s['main']
        calls = []
        mocks = dict(AGENT=self.root, workspace=lambda path: '/work', host_checks=lambda: ({'github'}, b'', b''),
                     sbx=lambda *args, **kw: calls.append(args), network=lambda *args: None,
                     attach_copilot=lambda *args: None, provision=lambda *args: None, configure_copilot=lambda *args: None)
        with patch.dict(main.__globals__, mocks), patch.dict('os.environ', {}, clear=True), \
                patch('sys.argv', ['pi-sbx']), patch('sys.stdin.isatty', return_value=True), \
                patch('sys.stdout.isatty', return_value=True), patch('builtins.print'):
            main()
        create, launch, cleanup = calls
        self.assertEqual(create[:2], ('create', 'shell'))
        self.assertEqual(create.count('--kit'), 1)
        self.assertEqual(create[create.index('--kit') + 1], str(s['ROOT'] / 'kits/pi.zip'))
        self.assertEqual(launch[:4], ('exec', '-it', '-w', '/work'))
        self.assertTrue(launch[-1].endswith('exec pi --no-approve'))
        self.assertEqual(cleanup, ('rm', '--force', create[3]))

    def test_policy(self):
        network = s['network']
        with patch.dict(network.__globals__, sbx=lambda *a, **kw: b'[{"resource":"**"}]'):
            with self.assertRaises(ValueError):
                network('test', s['HOSTS'])
        calls = []
        def fake(*args, **kwargs):
            calls.append(args)
            if args[1] == 'ls':
                return b'[]'
            if args[1] == 'check':
                allowed = args[-1] == 'registry.npmjs.org' and any(c[1] == 'allow' for c in calls)
                return json.dumps({'allowed': allowed})
        with patch.dict(network.__globals__, sbx=fake):
            network('test', s['HOSTS'])
        rule, = [c for c in calls if c[1] == 'allow']
        self.assertEqual(rule[3:5], ('--sandbox', 'test'))
        self.assertNotIn('*', rule[-1])
        self.assertTrue(all(h.endswith(':443') for h in rule[-1].split(',')))

    def test_no_github_override(self):
        entries = {k: {'url': 'https://' + h + '/mcp'} for k, h in s['SERVERS'].items()}
        (self.root / 'mcp.json').write_text(json.dumps({'mcpServers': entries}))
        files = s['config'](self.root, {})
        self.assertEqual(files['settings.json']['enabledModels'], s['PROVIDERS']['enabled_models'])
        self.assertEqual(files['settings.json']['defaultProvider'], 'github-copilot')
        gh = files['mcp.json']['mcpServers']['github']
        self.assertNotIn('url', gh)
        self.assertEqual(gh['args'], ['stdio'])
        self.assertEqual(gh['env']['GITHUB_PERSONAL_ACCESS_TOKEN'], '${GH_TOKEN}')
        calls = []
        with patch.dict(s['provision'].__globals__, sbx=lambda *a, **kw: calls.append(a), release_tools=lambda *a: None):
            s['provision']('test', {}, {}, files, b'', b'')
        self.assertFalse(any(c[0] == 'secret' for c in calls))

    def test_reject_bad_archive_before_install(self):
        tools = s['release_tools']
        with patch.dict(tools.__globals__, sbx=lambda *a, **kw: b'aarch64'), patch('subprocess.check_output', return_value=b'bad'):
            with self.assertRaisesRegex(ValueError, 'Bad checksum'):
                tools('test', True, lambda *a: self.fail('installed unverified archive'))

    def test_copilot_proxy(self):
        attach = s['attach_copilot']
        with patch.dict(attach.__globals__, sbx=unittest.mock.Mock()) as scoped:
            attach('test', 'placeholder')
            args = scoped['sbx'].call_args.args
            self.assertEqual(args[args.index('--sandbox') + 1], 'test')
            self.assertEqual(args[args.index('--host') + 1], s['COPILOT'])
            self.assertIn('print-bearer-token', args[args.index('--command') + 1])
            self.assertNotIn('--value', args)

    def test_account_model_scope(self):
        settings = {'enabledModels': ['github-copilot/*']}
        def entry(mid):
            return {'id': mid, 'model_picker_enabled': True, 'capabilities': {'type': 'chat'}}
        data = [entry('test-model'), entry('missing'),
                dict(entry('disabled'), policy={'state': 'disabled'}),
                dict(entry('hidden'), model_picker_enabled=False)]
        result = s['scope_copilot'](settings, {'data': data}, {'test-model', 'disabled', 'hidden'})
        self.assertEqual(result, ['test-model'])
        self.assertEqual(settings['defaultModel'], 'test-model')
        self.assertEqual(settings['enabledModels'], ['github-copilot/test-model'])
        with self.assertRaises(ValueError):
            s['scope_copilot'](settings, {'data': []}, set())

    def test_copilot_only(self):
        env = dict(OPENROUTER_API_KEY='placeholder', OPENAI_API_KEY='placeholder',
                   COPILOT_GITHUB_TOKEN='keep', GH_TOKEN='keep')
        subprocess.run(['bash', '-ec', s['CLEAN_PROVIDERS'] +
                        '[[ -z $OPENROUTER_API_KEY && -z $OPENAI_API_KEY && $COPILOT_GITHUB_TOKEN == keep && $GH_TOKEN == keep ]]'],
                       env=env, check=True)

    def test_denied_exit_code(self):
        result = subprocess.CompletedProcess(['sbx'], 1, b'{"allowed":false}')
        with patch('subprocess.run', return_value=result):
            s['check_policy']('test', 'example.com', 'deny')
            result.stdout = b'{}'
            with self.assertRaises(subprocess.CalledProcessError):
                s['check_policy']('test', 'example.com', 'deny')

    def test_kits_only_supply_reviewed_home_files(self):
        expected = {
            'pi': {'.pi-sbx/bootstrap.sh'},
            'new-relic': {'.local/bin/nr', '.pi/agent/skills/new-relic/SKILL.md'},
        }
        for name, paths in expected.items():
            kit = s['ROOT'] / 'kits' / name
            spec = s['yaml'].load((kit / 'spec.yaml').read_text(), Loader=s['PolicyLoader'])
            self.assertEqual(spec, {'schemaVersion': '2', 'kind': 'mixin', 'name': name})
            files = set()
            for file in kit.rglob('*'):
                self.assertFalse(file.is_symlink())
                if not file.is_dir():
                    files.add(str(file.relative_to(kit)))
            self.assertEqual(files, {'spec.yaml'} | {'files/home/' + path for path in paths})

    def test_direct_api_opt_in(self):
        ref = 'op://example/item/credential'
        self.assertNotIn('new_relic', s['SERVERS'])
        self.assertNotIn(s['APIS']['new_relic'], s['HOSTS'])
        refs = s['references']({}, {'OP_NEW_RELIC': ref})
        self.assertEqual(refs, {'new_relic': ref})
        calls = []
        provision = s['provision']
        with patch.dict(provision.__globals__, sbx=lambda *a, **kw: calls.append((a, kw)), release_tools=lambda *a: None):
            placeholders = s['create_sandbox']('test', '/work', 'copilot-token', refs)
            provision('test', refs, placeholders, {}, b'', b'')
        value = placeholders['new_relic']
        self.assertRegex(value, r'^pi-proxy-[0-9a-f]{48}$')
        self.assertIn('SBX_NEW_RELIC=' + value, calls[0][0])
        self.assertIn('COPILOT_GITHUB_TOKEN=copilot-token', calls[0][0])
        self.assertEqual(calls[1][0], ('secret', 'set-custom', '--sandbox', 'test', '--env', 'SBX_NEW_RELIC',
                                      '--host', s['APIS']['new_relic'], '--placeholder', value, '--ref', ref))
        self.assertNotIn(ref, str(calls[:1] + calls[2:]))
        self.assertIn('new-relic/SKILL.md', str(calls))
        create = calls[0][0]
        self.assertEqual(create.count('--kit'), 2)
        self.assertIn(str(s['ROOT'] / 'kits/new-relic.zip'), create)
        region = 'eu' if s['APIS']['new_relic'] == 'api.eu.newrelic.com' else 'us'
        self.assertIn('PI_SBX_NR_REGION=' + region, create)
        self.assertIn('.pi-sbx/bootstrap.sh', s['BOOT'])

    def test_guest_scripts_and_scoping(self):
        provision = s['provision']
        calls = []
        def fake(*args, **kwargs):
            calls.append(args)
            if args[0] == 'exec':
                subprocess.run(['bash', '-n', '-c', args[-1]], check=True)
        with patch.dict(provision.__globals__, sbx=fake, release_tools=lambda *a: None):
            provision('test', {'github': 'op://v/i/f'}, {'github': 'dummy'}, {'mcp.json': {}}, b'', b'')
        for cmd in calls:
            if cmd[0] == 'secret':
                self.assertIn('--sandbox', cmd)
                self.assertIn('--ref', cmd)
            else:
                self.assertNotIn('op://', str(cmd))


if __name__ == '__main__':
    unittest.main()
