// Task 4.1: a POST keeps one Idempotency-Key across its retries, so a clock-in
// or clock-out whose response was lost is not applied twice.
import { it, expect, vi, afterEach } from "vitest";
import { fetchWithRetry } from "../config";

afterEach(() => vi.unstubAllGlobals());

it("reuses one key and device time across retries of a POST", async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce({ status: 503 })
    .mockResolvedValueOnce({ status: 200 });
  vi.stubGlobal("fetch", fetch);
  vi.useFakeTimers();
  const p = fetchWithRetry("/employees/clock-in", { method: "POST", headers: { A: "1" } });
  await vi.runAllTimersAsync();
  expect((await p).status).toBe(200);
  vi.useRealTimers();
  const [h1, h2] = fetch.mock.calls.map(([, o]) => o.headers);
  expect(h1["Idempotency-Key"]).toBeTruthy();
  expect(h2["Idempotency-Key"]).toBe(h1["Idempotency-Key"]);
  expect(h2["X-Device-Time"]).toBe(h1["X-Device-Time"]);
  expect(h1.A).toBe("1");
});

it("adds nothing to a GET", async () => {
  const fetch = vi.fn().mockResolvedValue({ status: 200 });
  vi.stubGlobal("fetch", fetch);
  await fetchWithRetry("/employees/status");
  expect(fetch.mock.calls[0][1].headers).toBeUndefined();
});
