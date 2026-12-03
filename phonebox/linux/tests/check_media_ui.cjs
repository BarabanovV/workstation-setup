const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

(async () => {
  const browser = await chromium.launch({headless: true});
  try {
    for (const viewport of [{width: 305, height: 220}, {width: 280, height: 190}, {width: 450, height: 320}]) {
      const page = await browser.newPage({viewport});
      const errors = [];
      page.on('pageerror', error => errors.push(error.message));
      await page.addInitScript(() => {
        window.__events = {}; window.__runs = [];
        const last = {};
        window.phonebox = {on: (name, callback) => __events[name] = callback, run: (id, value) => {
          if (value !== undefined) {
            if (id.endsWith('-seek') && Math.abs(value * 1000000 - Math.round(value * 1000000)) > 0.00001) return;
            if (performance.now() - (last[id] ?? -Infinity) < 300) return;
            last[id] = performance.now();
          }
          __runs.push([id, value]);
        }};
      });
      await page.goto(pathToFileURL(path.resolve(__dirname, '../widgets/media.html')).href);
      let clock = 1000000;
      const fixture = {mode: 'youtube', selected: 'youtube', players: {}};
      for (const source of ['spotify', 'youtube']) fixture.players[source] = {
        source, available: true, playing: false, position_ms: 30000, duration_ms: 200000, rate: 1,
        title: 'Test title', artist: 'Test channel', album: '', cover: '', can_seek: true, can_play: true, can_bookmark: true,
        track_key: source + '-one', seek_token: 17, can_volume: true, volume_percent: 70, muted: false
      };
      const publish = () => page.evaluate(value => {
        __events.state({ts: value.sampled_at});
        __events.push({'media-cards': {data: value, expiresAt: value.sampled_at + 12000}});
      }, {...fixture, sampled_at: ++clock});
      const seekCalls = () => page.evaluate(() => __runs.filter(row => row[0] === 'ws11-media-youtube-seek'));
      const forward = page.locator('[data-skip="5000"]'), back = page.locator('[data-skip="-5000"]');
      const bookmark = page.locator('#bookmark');
      await publish();
      assert(await bookmark.isVisible() && await bookmark.isEnabled());
      await bookmark.click();
      assert.deepEqual(await page.evaluate(() => __runs.filter(row => row[0] === 'ws11-media-youtube-bookmark')), [['ws11-media-youtube-bookmark', 17]]);
      await bookmark.dispatchEvent('pointerdown');
      fixture.players.youtube.track_key = 'changed-during-bookmark-press';
      await publish(); await bookmark.dispatchEvent('click');
      assert.equal(await page.evaluate(() => __runs.filter(row => row[0] === 'ws11-media-youtube-bookmark').length), 1);
      await page.evaluate(value => __events.push({
        'media-cards': {data: value, expiresAt: value.sampled_at + 12000},
        'media-bookmark-result': {data: {ok: true, message: 'Момент 0:30 сохранён', at: value.sampled_at}, expiresAt: value.sampled_at + 4000}
      }), {...fixture, sampled_at: clock});
      assert.equal(await page.locator('#message').textContent(), 'Момент 0:30 сохранён');
      assert.equal(await page.locator('#message').getAttribute('data-ok'), 'true');
      clock += 5000;
      await page.evaluate(at => __events.state({ts: at}), clock);
      assert(await page.locator('#message').isHidden());
      await publish();
      assert(await forward.isVisible() && await back.isVisible());
      assert(await page.locator('[data-action="next"]').isHidden());
      await forward.click(); await forward.click(); await forward.click();
      await page.waitForTimeout(420);
      let calls = await seekCalls();
      assert(Math.abs(calls.at(-1)[1] - (17 + 45000 / 200000)) < 1e-8, 'three rapid taps add 15 seconds despite SDK throttling');
      assert.equal(await page.locator('#position').textContent(), '0:45');
      await back.click(); await page.waitForTimeout(370);
      calls = await seekCalls();
      assert(Math.abs(calls.at(-1)[1] - 17.2) < 1e-8, 'backward button subtracts five seconds');
      fixture.players.youtube.track_key = 'fractional-duration'; fixture.players.youtube.duration_ms = 3987061;
      fixture.players.youtube.position_ms = 30000;
      await publish(); await forward.click(); await page.waitForTimeout(370);
      assert(Math.abs(((await seekCalls()).at(-1)[1] - 17) * 3987061 - 35000) < 3, 'seek value matches the agent numeric step');
      fixture.players.youtube.track_key = 'near-start'; fixture.players.youtube.duration_ms = 200000;
      fixture.players.youtube.position_ms = 3000;
      await publish(); await back.click(); await page.waitForTimeout(370);
      assert.equal((await seekCalls()).at(-1)[1], 17, 'backward seek clamps at zero');
      assert.equal(await page.locator('#position').textContent(), '0:00');
      fixture.players.youtube.track_key = 'near-end'; fixture.players.youtube.position_ms = 199000;
      await publish(); await forward.click(); await page.waitForTimeout(370);
      assert(Math.abs((await seekCalls()).at(-1)[1] - (17 + 199750 / 200000)) < 1e-8, 'forward seek clamps before the end');
      fixture.players.youtube.track_key = 'queued-one'; fixture.players.youtube.position_ms = 30000;
      await publish(); await forward.click(); await forward.click();
      const beforeSwitch = (await seekCalls()).length;
      fixture.mode = 'spotify'; await publish(); await page.waitForTimeout(420);
      assert(await bookmark.isHidden());
      assert.equal((await seekCalls()).length, beforeSwitch, 'queued seek is cancelled on source switch');
      assert(await forward.isHidden() && await page.locator('[data-action="next"]').isVisible());
      fixture.mode = 'youtube'; fixture.players.youtube.track_key = 'queued-two';
      await publish(); await forward.click(); await forward.click();
      const beforeTrack = (await seekCalls()).length;
      fixture.players.youtube.track_key = 'another-video'; fixture.players.youtube.seek_token = 18;
      await publish(); await page.waitForTimeout(420);
      assert.equal((await seekCalls()).length, beforeTrack, 'queued seek is cancelled on video change');
      fixture.players.youtube.can_seek = false; fixture.players.youtube.can_bookmark = false; await publish();
      assert(await forward.isDisabled() && await back.isDisabled());
      assert(await bookmark.isDisabled());
      const boxes = await page.locator('button:visible,input:visible').evaluateAll(elements => elements.map(element => {
        const r = element.getBoundingClientRect(); return {x: r.x, y: r.y, right: r.right, bottom: r.bottom};
      }));
      assert(boxes.every(r => r.x >= 0 && r.y >= 0 && r.right <= viewport.width + 1 && r.bottom <= viewport.height + 1));
      assert.deepEqual(errors, []);
      await page.close();
    }
    console.log('PASS: five-second seeks, bookmarks, stale commands, notices, Spotify controls and three widget sizes');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
