"""realtime-client.js polling fallback: one poller, paused while hidden (THU-477).

Runs static/realtime-client.js in node with minimal browser stubs; skipped
when node is not installed.
"""
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(__file__), '..')

_HARNESS = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[1], 'utf8');
const intervals = [];
let polls = 0;
global.document = {
  hidden: false,
  getElementById: () => ({}), createElement: () => ({}), head: { appendChild() {} },
};
global.window = global;
global.setInterval = (fn) => { intervals.push(fn); return intervals.length; };
global.clearInterval = () => {};
global.fetch = async () => { polls++; return { ok: true, status: 200, json: async () => ({ events: [] }) }; };
const RealtimeClient = new Function(src + '\nreturn RealtimeClient;')();
const c = new RealtimeClient('alice', false);
c.fallbackToPolling();
c.fallbackToPolling();  // SSE onerror firing again must not add a second poller
const afterStart = polls;  // initial poll()
document.hidden = true;
intervals[0]();
const hiddenPolls = polls - afterStart;
document.hidden = false;
intervals[0]();
console.log(JSON.stringify({ intervals: intervals.length, hiddenPolls, visiblePolls: polls - afterStart }));
"""


@unittest.skipUnless(shutil.which('node'), 'node not installed')
class RealtimePollingTest(unittest.TestCase):
    def test_single_poller_and_paused_when_hidden(self):
        out = subprocess.run(
            ['node', '-e', _HARNESS, os.path.join(ROOT, 'static', 'realtime-client.js')],
            capture_output=True, text=True, timeout=30, check=True,
        ).stdout.strip().splitlines()[-1]
        self.assertEqual(out, '{"intervals":1,"hiddenPolls":0,"visiblePolls":1}')


if __name__ == '__main__':
    unittest.main()
