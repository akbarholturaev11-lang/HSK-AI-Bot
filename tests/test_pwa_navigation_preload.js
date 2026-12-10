"use strict";
// Run the actual worker. Navigation responses must never touch Cache Storage.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync("app/static/iphone-pwa-sw.js", "utf8");

function worker(navigationPreload) {
  const handlers = {}, fetched = [], calls = [];
  const self = {
    location: {origin: "https://hsk.test"},
    registration: {navigationPreload},
    addEventListener: (key, fn) => {handlers[key] = fn;},
    clients: {claim: async () => {calls.push("claim");}}
  };
  vm.runInNewContext(source, {self, URL, Promise,
    caches: {keys: async () => [], open: () => {throw Error("navigation used cache");}},
    fetch: async request => {fetched.push(request); return new Response("network");}});
  return {handlers, fetched, calls};
}

async function navigation(sw, preloadResponse, changes = {}) {
  const request = {method: "GET", mode: "navigate", headers: new Headers(),
    url: "https://hsk.test/iphone-pwa/course?lang=ru&notice=1", ...changes};
  let response;
  sw.handlers.fetch({request, preloadResponse, respondWith: value => {response = value;}});
  return {request, response: await response};
}

(async () => {
  for (const preload of [undefined, {enable: async () => {}},
    {enable: async () => {throw Error("unavailable");}},
    {enable: () => {throw Error("unavailable");}}]) {
    const sw = worker(preload);
    let active;
    sw.handlers.activate({waitUntil: promise => {active = promise;}});
    await active;
    assert.deepEqual(sw.calls, ["claim"], "failed/unsupported preload cannot block activation");
  }
  let enabled = 0;
  const sw = worker({enable: async () => {enabled++;}});
  let active;
  sw.handlers.activate({waitUntil: promise => {active = promise;}});
  await active;
  assert.equal(enabled, 1);
  for (const status of [200, 303, 401, 403, 503]) {
    const original = new Response("server-owned", {status,
      headers: {"Cache-Control": "no-store", Location: "/iphone-pwa"}});
    assert.equal((await navigation(sw, Promise.resolve(original))).response, original);
  }
  assert.equal(sw.fetched.length, 0, "preloaded responses must not be fetched twice");
  for (const preload of [undefined, Promise.resolve(undefined), Promise.reject(Error("offline"))]) {
    const before = sw.fetched.length;
    const result = await navigation(sw, preload);
    assert.equal(await result.response.text(), "network");
    assert.equal(sw.fetched.length, before + 1);
    assert.equal(sw.fetched.at(-1), result.request, "preserve the original credentials/redirect policy");
  }
  for (const changes of [{method: "POST"}, {mode: "cors"},
    {url: "https://other.test/iphone-pwa/course"},
    {url: "https://hsk.test/api/v3/pwa/map"},
    {headers: new Headers({Range: "bytes=0-4"})}]) {
    const before = sw.fetched.length;
    assert.equal((await navigation(sw, undefined, changes)).response, undefined);
    assert.equal(sw.fetched.length, before);
  }
  console.log("PWA navigation preload: activation, one request, server denials, fallback and cache isolation passed");
})().catch(error => {console.error(error); process.exitCode = 1;});
