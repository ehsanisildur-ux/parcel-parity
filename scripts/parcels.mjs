import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const owner = "npm";
const repository = "node-semver";
const commit = "281055e7716ef0415a8826972471331989ede58c";
const packageName = "semver";
const version = "7.7.2";
const sourceBase = `https://raw.githubusercontent.com/${owner}/${repository}/${commit}/`;
const deliveryBase = `https://cdn.jsdelivr.net/npm/${packageName}@${version}/`;
const paths = ["LICENSE", "index.js", "test/functions/clean.js"];
const rewards = [10n, 20n, 30n].map(value => value * 10n ** 15n);
export const deposit = rewards.reduce((sum, amount) => sum + amount, 0n);
export const ttl = 180;

export const sha = input => createHash("sha256").update(input).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") {
    assert(Number.isSafeInteger(Number(value)));
    return Number(value);
  }
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

async function obtain(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(20000) });
  if (!response.ok) return { http: response.status, result: "unavailable" };
  assert.equal(response.status, 200);
  const body = Buffer.from(await response.arrayBuffer());
  assert(body.length > 0 && body.length <= 131072);
  return { http: 200, result: "read", bytes: body.length, sha256: sha(body) };
}

export async function independentlyEvaluate() {
  const observations = await Promise.all(paths.map(async path => {
    const [reference, delivery] = await Promise.all([obtain(sourceBase + path), obtain(deliveryBase + path)]);
    return { path, reference, delivery, match: reference.result === "read" && reference.sha256 === delivery.sha256 };
  }));
  assert.deepEqual(observations.map(item => item.match), [true, true, false]);
  assert.equal(observations[2].reference.http, 200);
  assert.equal(observations[2].delivery.http, 404);
  return canonical(observations);
}

export function stepsFor(supplier) {
  return [
    { label: "deploy" },
    { label: "open", method: "open_order", args: [supplier, owner, repository, commit, packageName, version, paths, rewards, BigInt(ttl)], value: deposit },
    { label: "settle", method: "settle", args: [1n], nondet: true },
    { label: "refund", method: "refund", args: [1n] },
  ];
}

export function expectedOrders(opened, supplier, sponsor, observations) {
  assert.equal(opened.supplier.toLowerCase(), supplier.toLowerCase());
  assert.equal(opened.sponsor.toLowerCase(), sponsor.toLowerCase());
  assert(Number.isSafeInteger(opened.expires));
  const checked = {
    id: "1", sponsor: opened.sponsor, supplier: opened.supplier, source_base: sourceBase,
    delivery_base: deliveryBase, expires: opened.expires, deposit_wei: String(deposit),
    locked_wei: String(deposit), released_wei: "0", refunded_wei: "0",
    files: paths.map((path, i) => ({ path, reward_wei: String(rewards[i]), paid: false, evidence: null })),
  };
  const released = rewards.filter((_, i) => observations[i].match).reduce((sum, amount) => sum + amount, 0n);
  const settled = {
    ...checked, locked_wei: String(deposit - released), released_wei: String(released),
    files: checked.files.map((file, i) => ({ ...file, paid: observations[i].match, evidence: observations[i] })),
  };
  const refunded = { ...settled, locked_wei: "0", refunded_wei: settled.locked_wei };
  return [checked, settled, refunded].map(canonical);
}
