"""Exercise the distributed Agent Plugins manifest without a user profile or network."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1] / 'plugins' / 'enfuse'


def manifest(path):
    return json.loads((PLUGIN / path).read_text(encoding='utf-8'))


class PluginPackageTests(unittest.TestCase):
    def test_portable_community_server_declares_stdio(self):
        config = manifest('mcp.json')
        self.assertEqual(config['$schema'], 'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json')
        server = config['mcpServers']['community']
        self.assertEqual(server['type'], 'stdio')
        self.assertEqual(server['command'], 'python3')
        self.assertEqual(server['args'], ['${PLUGIN_ROOT}/server/run.py', 'serve'])

    def test_packaged_server_initializes_and_lists_tools(self):
        server = manifest('mcp.json')['mcpServers']['community']
        args = [arg.replace('${PLUGIN_ROOT}', str(PLUGIN)) for arg in server['args']]
        messages = [
            dict(jsonrpc='2.0', id=1, method='initialize',
                 params=dict(protocolVersion='2025-06-18', capabilities={},
                             clientInfo=dict(name='package-test', version='1'))),
            dict(jsonrpc='2.0', method='notifications/initialized'),
            dict(jsonrpc='2.0', id=2, method='tools/list'),
        ]
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run([server['command'], *args], cwd=home,
                                    env={'HOME': home, 'PATH': os.environ['PATH']},
                                    input=''.join(json.dumps(m) + '\n' for m in messages),
                                    text=True, capture_output=True, timeout=15, check=True)
        hello, catalog = map(json.loads, result.stdout.splitlines())
        self.assertEqual([hello['id'], catalog['id']], [1, 2])
        version = manifest('plugin.json')['version']
        self.assertEqual(manifest('.claude-plugin/plugin.json')['version'], version)
        self.assertEqual(hello['result']['serverInfo'], {'name': 'enfuse', 'version': version})
        names = {tool['name'] for tool in catalog['result']['tools']}
        self.assertTrue({'enfuse_connect', 'enfuse_status'} <= names)
