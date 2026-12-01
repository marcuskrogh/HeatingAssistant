/**
 * Harness: Tuning preview async job — polling, time limit, and error text.
 *
 * Run: node tests/panel_preview_job.harness.mjs
 */
import {
  previewFailureMessage,
  previewTimeoutSeconds,
  runPreviewJob,
} from '../heatingassistant/app/static/js/preview-job.js';

function assertEqual(actual, expected, message) {
  if (actual !== expected) {
    throw new Error(`${message}: expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`);
  }
}

// A fake clock: sleep advances time instantly.
function clock() {
  let t = 0;
  return {
    now: () => t,
    sleep: async (ms) => { t += ms; },
  };
}

function httpError(status, body) {
  const err = new Error(`${status}: ${JSON.stringify(body)}`);
  err.status = status;
  err.body = body;
  return err;
}

// ── Time limit ──────────────────────────────────────────────────────────────
assertEqual(previewTimeoutSeconds(600), 660, 'live cap 600 → 660 s');
assertEqual(previewTimeoutSeconds(60), 120, 'default cap 60 → 120 s');
assertEqual(previewTimeoutSeconds(undefined), 120, 'missing cap uses the default 60 s');
assertEqual(previewTimeoutSeconds(Number.NaN), 120, 'NaN cap uses the default 60 s');

// ── Error text ──────────────────────────────────────────────────────────────
assertEqual(
  previewFailureMessage({ kind: 'error', error: 'controller_busy' }),
  'The controller is busy with a live solve. Try again in a moment.',
  'controller_busy',
);
assertEqual(
  previewFailureMessage({ kind: 'http', status: 409, error: 'preview_in_progress' }),
  'A preview is already running.',
  'preview_in_progress',
);
assertEqual(
  previewFailureMessage({ kind: 'http', status: 404, error: 'preview_job_not_found' }),
  'The preview was lost (the app may have restarted). Try again.',
  'preview_job_not_found',
);
assertEqual(
  previewFailureMessage({ kind: 'timeout', limitS: 660 }),
  'The preview took too long (over 660 s).',
  'timeout',
);
assertEqual(
  previewFailureMessage({ kind: 'http', status: 500, error: 'boom' }),
  'Preview failed: HTTP 500: boom',
  'HTTP error with an error string',
);
assertEqual(
  previewFailureMessage({ kind: 'http', status: 502, detail: '502 Bad Gateway: upstream' }),
  'Preview failed: HTTP 502: 502 Bad Gateway: upstream',
  'HTTP error without a JSON body',
);
assertEqual(
  previewFailureMessage({ kind: 'http', status: 0, detail: 'Failed to fetch' }),
  'Preview failed: Network error: Failed to fetch',
  'network error',
);
assertEqual(
  previewFailureMessage({ kind: 'error', error: 'ValueError: bad horizon' }),
  'ValueError: bad horizon',
  'unknown error is shown verbatim',
);

// ── Done after polling ──────────────────────────────────────────────────────
{
  const c = clock();
  const polls = [];
  const ticks = [];
  let n = 0;
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async (id) => {
      polls.push(id);
      n += 1;
      return n < 3
        ? { job_id: id, status: 'running' }
        : { job_id: id, status: 'done', result: { rooms: { living_room: {} } } };
    },
    timeoutS: 660,
    onTick: (s) => ticks.push(s),
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.ok, true, 'done job is ok');
  assertEqual(Object.keys(outcome.result.rooms)[0], 'living_room', 'done job returns result');
  assertEqual(polls.length, 3, 'polled until done');
  assertEqual(polls.every((id) => id === 'abc'), true, 'polls use the started job id');
  assertEqual(JSON.stringify(ticks), '[0,1,2]', 'one tick per second with elapsed seconds');
}

// ── Failed job ──────────────────────────────────────────────────────────────
{
  const c = clock();
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async (id) => ({ job_id: id, status: 'failed', error: 'controller_busy' }),
    timeoutS: 660,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.ok, false, 'failed job is not ok');
  assertEqual(outcome.message, 'The controller is busy with a live solve. Try again in a moment.', 'failed job message');
}

// ── Start conflict (409) ────────────────────────────────────────────────────
{
  let polled = false;
  const outcome = await runPreviewJob({
    start: async () => { throw httpError(409, { error: 'preview_in_progress', job_id: 'x', status: 'running' }); },
    poll: async () => { polled = true; return {}; },
    timeoutS: 660,
    sleep: async () => {},
  });
  assertEqual(outcome.message, 'A preview is already running.', '409 message');
  assertEqual(polled, false, '409 does not poll');
}

// ── Lost job (404 while polling) ────────────────────────────────────────────
{
  const c = clock();
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async () => { throw httpError(404, { error: 'preview_job_not_found' }); },
    timeoutS: 660,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.message, 'The preview was lost (the app may have restarted). Try again.', '404 message');
}

// ── Client time limit ───────────────────────────────────────────────────────
{
  const c = clock();
  let polls = 0;
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async (id) => { polls += 1; return { job_id: id, status: 'running' }; },
    timeoutS: 120,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.message, 'The preview took too long (over 120 s).', 'timeout message');
  assertEqual(polls, 120, 'polls once a second until the limit');
}

// ── Network error while polling ─────────────────────────────────────────────
{
  const c = clock();
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async () => { throw new TypeError('Failed to fetch'); },
    timeoutS: 660,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.message, 'Preview failed: Network error: Failed to fetch', 'network error message');
}

// ── Old-style {error} inside a done result ──────────────────────────────────
{
  const c = clock();
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async (id) => ({ job_id: id, status: 'done', result: { error: 'outdoor_temperature_unavailable' } }),
    timeoutS: 660,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.ok, false, 'error inside result is a failure');
  assertEqual(
    outcome.message,
    'Outdoor temperature is unavailable. A current reading is required to run the preview.',
    'outdoor temperature message',
  );
}

// ── Cancelled when the page is destroyed ────────────────────────────────────
{
  const c = clock();
  let cancelled = false;
  let polls = 0;
  const outcome = await runPreviewJob({
    start: async () => ({ job_id: 'abc', status: 'running' }),
    poll: async (id) => { polls += 1; cancelled = true; return { job_id: id, status: 'running' }; },
    timeoutS: 660,
    isCancelled: () => cancelled,
    sleep: c.sleep,
    now: c.now,
  });
  assertEqual(outcome.cancelled, true, 'cancel stops polling');
  assertEqual(polls, 1, 'no poll after cancel');
}

console.log('panel preview job harness: ok');
