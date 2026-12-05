// Switch the SK0L27 through Skydimo's local JSON-RPC interface.
const { execFileSync } = require('node:child_process');
const path = require('node:path');

const mode = process.argv[2];
const effect = { screen: 'ScreenMirror', music: 'AudioVisualizer', sync: 'AudioSync' }[mode];
let deviceId = process.env.SKYDIMO_DEVICE_ID;
const ps = path.join(process.env.SystemRoot, 'System32', 'WindowsPowerShell', 'v1.0', 'powershell.exe');
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

function findCorePort() {
  const command = [
    "$dir = Join-Path $env:ProgramFiles 'Skydimo'",
    "$core = Get-Process skydimo-core -ErrorAction SilentlyContinue | Where-Object Path -eq (Join-Path $dir 'skydimo-core.exe') | Select-Object -First 1",
    "if (!$core) { Start-Process (Join-Path $dir 'launcher.exe') -ArgumentList '--autostart-silent' -WindowStyle Hidden }",
    "for ($i=0; $i -lt 40; $i++) {",
    "  $core = Get-Process skydimo-core -ErrorAction SilentlyContinue | Where-Object Path -eq (Join-Path $dir 'skydimo-core.exe') | Select-Object -First 1",
    "  if ($core) { $port = Get-NetTCPConnection -State Listen -OwningProcess $core.Id -ErrorAction SilentlyContinue | Where-Object { $_.LocalAddress -eq '127.0.0.1' -and $_.LocalPort -ne 38967 } | Select-Object -First 1 -ExpandProperty LocalPort; if ($port) { $port; break } }",
    "  Start-Sleep -Milliseconds 500",
    "}"
  ].join('\n');
  const port = execFileSync(ps, ['-NoProfile', '-NonInteractive', '-Command', command],
    { windowsHide: true, encoding: 'utf8', timeout: 45000 }).trim();
  if (!/^\d+$/.test(port)) throw new Error('Skydimo Core did not start.');
  return port;
}

async function main() {
  if (!effect && mode !== 'off') throw new Error('Use screen, sync, music or off.');
  const port = Number(process.argv[3]);
  const validPort = Number.isInteger(port) && port > 0 && port <= 65535;
  const socket = new WebSocket('ws://127.0.0.1:' + (validPort ? port : findCorePort()));
  const requests = new Map();
  let nextId = 0;
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    const request = requests.get(message.id);
    if (!request) return;
    requests.delete(message.id);
    if (message.error) request.reject(new Error(message.error.message));
    else request.resolve(message.result);
  };
  function call(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++nextId;
      requests.set(id, { resolve, reject });
      socket.send(JSON.stringify({ jsonrpc: '2.0', method, params, id }));
    });
  }
  const timer = setTimeout(() => { console.error('Skydimo timed out.'); process.exit(1); }, 30000);
  try {
    await new Promise((resolve, reject) => {
      socket.onopen = resolve;
      socket.onerror = () => reject(new Error('Cannot connect to Skydimo.'));
    });
    for (let i = 0; i < 45; i++) {
      const devices = await call('get_devices');
      if (!deviceId) {
        const matches = devices.filter(device => device.id?.startsWith('Skydimo-Skydimo_SK0L27-'));
        if (matches.length > 1) throw new Error('Set SKYDIMO_DEVICE_ID to select a controller.');
        deviceId = matches[0]?.id;
      }
      const target = deviceId && devices.find(device => device.id === deviceId);
      if (target) {
        const scope = { port: target.port, outputId: 'out1' };
        if (mode !== 'off') await call('set_scope_effect', { ...scope, effectId: effect });
        if (mode === 'off' || target.power?.effective_is_off)
          await call('set_scope_power', { ...scope, off: mode === 'off' });
        // PhoneBox shows the last mode confirmed by a desktop shortcut.
        // The lighting action also works when PhoneBox is closed.
        try {
          const modes = { ScreenMirror: 'screen', AudioVisualizer: 'up', AudioSync: 'right' };
          for (let attempt = 0; attempt < 8; attempt++) {
            const updated = (await call('get_devices')).find(device => device.id === deviceId);
            const confirmed = mode === 'off' ? updated?.power?.effective_is_off :
              updated && !updated.power?.effective_is_off && updated.mode?.effective_effect_id === effect;
            if (confirmed) {
              await fetch('http://127.0.0.1:8765/api/push/skydimo-mode', {
                method: 'POST', headers: { 'Content-Type': 'text/plain' },
                body: mode === 'off' ? 'off' : modes[effect], signal: AbortSignal.timeout(1200)
              });
              break;
            }
            await wait(120);
          }
        } catch { /* Status reporting is optional. */ }
        return;
      }
      await wait(500);
    }
    throw new Error('SK0L27 is disconnected.');
  } finally {
    socket.close();
    clearTimeout(timer);
  }
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
