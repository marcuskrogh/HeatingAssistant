/**
 * Asynchronous Tuning preview job: start, poll, and turn failures into text.
 *
 * The synchronous preview can run for minutes and the ingress proxy drops a
 * request after about 30 s, so the panel starts a job and polls it instead.
 * Contract (PR #728):
 *
 *   POST /api/forecasts/preview/jobs      -> 200 {job_id, status: "running"}
 *                                          -> 409 {error: "preview_in_progress", job_id, status}
 *   GET  /api/forecasts/preview/jobs/<id> -> 200 {job_id, status: "running"}
 *                                          -> 200 {job_id, status: "done", result}
 *                                          -> 200 {job_id, status: "failed", error}
 *                                          -> 404 {error: "preview_job_not_found"}
 *
 * Poll every second. Give up after ``nmpc_max_compute_s + 60`` seconds.
 */

export const PREVIEW_POLL_INTERVAL_MS = 1000;
export const PREVIEW_TIMEOUT_MARGIN_S = 60;
export const DEFAULT_NMPC_MAX_COMPUTE_S = 60;

const ERROR_TEXT = {
  controller_busy: 'The controller is busy with a live solve. Try again in a moment.',
  preview_in_progress: 'A preview is already running.',
  preview_job_not_found: 'The preview was lost (the app may have restarted). Try again.',
  outdoor_temperature_unavailable:
    'Outdoor temperature is unavailable. A current reading is required to run the preview.',
};

/** Client time limit in seconds for one preview job. */
export function previewTimeoutSeconds(nmpcMaxComputeS) {
  const cap = Number(nmpcMaxComputeS);
  const base = Number.isFinite(cap) && cap > 0 ? cap : DEFAULT_NMPC_MAX_COMPUTE_S;
  return base + PREVIEW_TIMEOUT_MARGIN_S;
}

/**
 * Text for the preview card from a failure.
 *
 * ``failure`` is one of:
 *   {kind: 'error', error}                  job failed, or an error body with a code
 *   {kind: 'http', status, error?, detail?} HTTP or network failure
 *   {kind: 'timeout', limitS}               client time limit reached
 */
export function previewFailureMessage(failure) {
  if (!failure || typeof failure !== 'object') return 'Preview failed.';
  if (failure.kind === 'timeout') {
    return `The preview took too long (over ${Math.round(failure.limitS)} s).`;
  }
  const code = typeof failure.error === 'string' ? failure.error : '';
  if (code && ERROR_TEXT[code]) return ERROR_TEXT[code];
  if (failure.kind === 'http') {
    const status = failure.status ? `HTTP ${failure.status}` : 'Network error';
    const reason = code || (typeof failure.detail === 'string' ? failure.detail : '');
    return reason ? `Preview failed: ${status}: ${reason}` : `Preview failed: ${status}.`;
  }
  return code || 'Preview failed.';
}

/** Map a thrown transport error to a failure object. */
export function failureFromError(err) {
  const status = Number(err?.status) || 0;
  const body = err?.body;
  const error = body && typeof body === 'object' && typeof body.error === 'string'
    ? body.error
    : undefined;
  const detail = typeof body === 'string' && body ? body : (err?.message || String(err ?? ''));
  return { kind: 'http', status, error, detail };
}

const defaultSleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Start one preview job and poll it to the end.
 *
 * Resolves to ``{ok: true, result}`` when the job is done, or
 * ``{ok: false, failure, message}``; ``{ok: false, cancelled: true}`` when
 * ``isCancelled()`` turns true. It never rejects.
 *
 * ``start()`` and ``poll(jobId)`` return the parsed JSON body and throw on an
 * HTTP or network error, with ``err.status`` and ``err.body`` when known.
 */
export async function runPreviewJob({
  start,
  poll,
  timeoutS,
  intervalMs = PREVIEW_POLL_INTERVAL_MS,
  onTick = () => {},
  isCancelled = () => false,
  sleep = defaultSleep,
  now = () => Date.now(),
}) {
  const startedAt = now();
  const elapsedS = () => (now() - startedAt) / 1000;
  const fail = (failure) => ({ ok: false, failure, message: previewFailureMessage(failure) });

  let body;
  try {
    body = await start();
  } catch (err) {
    return fail(failureFromError(err));
  }
  const settled = settle(body);
  if (settled) return settled.ok ? settled : fail(settled.failure);
  const jobId = body?.job_id;
  if (!jobId) return fail({ kind: 'error', error: body?.error || 'preview_start_failed' });

  for (;;) {
    onTick(elapsedS());
    if (elapsedS() >= timeoutS) return fail({ kind: 'timeout', limitS: timeoutS });
    await sleep(intervalMs);
    if (isCancelled()) return { ok: false, cancelled: true };
    try {
      body = await poll(jobId);
    } catch (err) {
      return fail(failureFromError(err));
    }
    if (isCancelled()) return { ok: false, cancelled: true };
    const outcome = settle(body);
    if (outcome) return outcome.ok ? outcome : fail(outcome.failure);
  }
}

// Classify a job body: null while running, else {ok, result} or {ok: false, failure}.
function settle(body) {
  if (!body || typeof body !== 'object') {
    return { ok: false, failure: { kind: 'error', error: 'empty_response' } };
  }
  if (body.status === 'done') {
    const result = body.result || {};
    // The synchronous preview reported some failures as {error} with HTTP 200.
    if (typeof result.error === 'string') return { ok: false, failure: { kind: 'error', error: result.error } };
    return { ok: true, result };
  }
  if (body.status === 'failed') {
    return { ok: false, failure: { kind: 'error', error: String(body.error || 'preview_failed') } };
  }
  if (body.status === 'running') return null;
  if (typeof body.error === 'string') return { ok: false, failure: { kind: 'error', error: body.error } };
  return { ok: false, failure: { kind: 'error', error: `unexpected_status: ${body.status}` } };
}
