// Run only against the generated static editor and a synthetic inventory. No Home Assistant is contacted.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { readFile, mkdir } from "node:fs/promises";
import { resolve, extname, sep } from "node:path";
import { pathToFileURL } from "node:url";

const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE).href);
const root = resolve("screen_manager/app/static");
const output = resolve("hebrew-editor-screenshots");
await mkdir(output, { recursive: true });
const mime = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".woff": "font/woff", ".woff2": "font/woff2", ".wasm": "application/wasm",
  ".webp": "image/webp", ".png": "image/png", ".json": "application/json" };
const grid = { columns: 2, rows: 3 };
const page = { id: "bench-page", navigation: { excludeFromPagination: false }, tiles: [],
  topbar: { title: { source: "text", text: "שלום עולם AC 2" }, leading: [], trailing: [] } };
const inventory = { connected: true, csrf: "bench", entities: [], builtin: [], screens: [{
  id: "bench", name: "מסך בדיקה", online: true, language: "he", firmware: "0.56.0", page_capability: "ready",
  shape: { width: 800, height: 480, ...grid }, source_grid: grid, layout: { title: "מסך בדיקה", tiles: [] },
  page_document: { format: "pages-v2", sourceGrid: grid, revision: "bench-rev", layout: {
    title: "מסך בדיקה", homePageId: page.id, pages: [page] }, workspace: { revision: "bench-workspace", positions: {} } }
}] };
// The user's confirmed smaller board has its real catalog dimensions and a pair of ordinary switch tiles.
const smallShape = JSON.parse(await readFile("screen_manager/app/boards.json", "utf8")).guition;
const smallGrid = { columns: smallShape.columns, rows: smallShape.rows };
const smallTiles = [
  { id: "small-ac", entity: "switch.ac", name: "מזגן AC 2", slot: 0 },
  { id: "small-boiler", entity: "switch.boiler", name: "דוד (12:30)", slot: 1 }
];
inventory.entities.push(...smallTiles.map(t => ({ id: t.entity, name: t.name, state: "on", tile: true })));
inventory.screens.push({
  id: "small", name: "מסך 4 אינץ׳", board: "guition", firmware: smallShape.firmware, language: "he", online: true, page_capability: "ready",
  shape: smallShape, source_grid: smallGrid, layout: { title: "מסך 4 אינץ׳", tiles: smallTiles },
  page_document: { format: "pages-v2", sourceGrid: smallGrid, revision: "small-rev", layout: {
    title: "מסך 4 אינץ׳", homePageId: "small-page", pages: [{
      ...page, id: "small-page",
      tiles: smallTiles.map(t => ({ id: t.id, content: { kind: "entity", entityId: t.entity },
        appearance: { label: t.name }, interaction: {}, placement: { row: 0, column: t.slot, columns: 1, rows: 1 } }))
    }]
  }, workspace: { revision: "small-workspace", positions: {} } }
});
const server = createServer(async (req, res) => {
  try {
    const path = new URL(req.url, "http://localhost").pathname;
    if (path === "/api/inventory") {
      res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify(inventory)); return;
    }
    if (path === "/api/events") { res.writeHead(200, { "content-type": "text/event-stream" }); res.end(": bench\n\n"); return; }
    if (path.startsWith("/api/")) { res.writeHead(200, { "content-type": "application/json" }); res.end("{}"); return; }
    const file = resolve(root, "." + (path === "/" ? "/index.html" : path));
    if (!file.startsWith(root + sep)) { res.writeHead(403); res.end(); return; }
    const data = await readFile(file); res.writeHead(200, { "content-type": mime[extname(file)] || "application/octet-stream" }); res.end(data);
  } catch { res.writeHead(404); res.end(); }
});
await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
const base = "http://127.0.0.1:" + server.address().port;
let browser;
const direction = locator => locator.evaluate(el => getComputedStyle(el).direction);
const width = locator => locator.evaluate(el => el.getBoundingClientRect().width);
const rect = locator => locator.boundingBox();
async function stable(locator) { await locator.waitFor({ state: "visible" }); await locator.page().waitForTimeout(320); }
async function newPage(locale, viewport, screen = "bench") {
  const context = await browser.newContext({ locale, viewport });
  await context.addInitScript(() => localStorage.setItem("esp-screens.welcome-seen", "1"));
  // The test cannot reach any real services, including externally linked sites.
  await context.route("**/*", route => route.request().url().startsWith(base + "/") ? route.continue() : route.abort());
  const view = await context.newPage();
  await view.goto(base + "/#/screens/" + screen);
  return { context, view };
}
try {
  browser = await chromium.launch({ executablePath: process.env.CHROME_BIN, headless: true, args: ["--no-sandbox"] });
  for (const [locale, dir] of [["he-IL", "rtl"], ["en-US", "ltr"]]) {
    const { context, view } = await newPage(locale, { width: 1440, height: 900 });
    try {
      const sidebar = view.locator(".app > .side"), main = view.locator(".app > .main");
      await stable(sidebar);
      assert.equal(await view.locator("html").getAttribute("dir"), dir);
      const sideRect = await rect(sidebar), mainRect = await rect(main);
      assert.ok(dir === "rtl" ? sideRect.x >= mainRect.x + mainRect.width - 2 : sideRect.x + sideRect.width <= mainRect.x + 2,
        "sidebar is on the expected side");
      const label = await view.locator("#open-settings").innerText();
      if (dir === "rtl") assert.match(label, /[\u0590-\u05ff]/u);
      const edge = view.locator(".side-resize");
      const before = await width(sidebar);
      await edge.focus(); await edge.press(dir === "rtl" ? "ArrowLeft" : "ArrowRight");
      await view.waitForTimeout(320);
      assert.ok(await width(sidebar) > before + 5, "physical arrow widens sidebar");
      // The empty screen has physical cell 0 on the left of cell 1, in both editor languages.
      const device = view.locator(".device").first();
      await stable(device);
      assert.equal(await direction(device), "ltr");
      const title = device.locator(".bar-name");
      const labelGeometry = await title.evaluate(el => ({ direction: getComputedStyle(el).direction,
        anchor: getComputedStyle(el).textAnchor, boxX: el.getBBox().x,
        hebrew: el.getStartPositionOfChar(0).x, latinA: el.getStartPositionOfChar(10).x, latinC: el.getStartPositionOfChar(11).x }));
      assert.equal(labelGeometry.direction, "rtl", "Hebrew label direction is independent of editor language");
      assert.equal(labelGeometry.anchor, "end", "RTL title remains left-anchored in its physical slot");
      assert.ok(labelGeometry.boxX >= -2 && labelGeometry.hebrew > labelGeometry.latinA && labelGeometry.latinA < labelGeometry.latinC, "Hebrew and Latin runs retain their reading order");
      const bot = view.locator(".bot-fab:not(.docked)");
      await stable(bot);
      const buttonRect = await rect(bot);
      assert.ok(dir === "rtl" ? buttonRect.x < 40 : buttonRect.x + buttonRect.width > 1400, "floating assistant stays off the navigation sidebar");
      const first = await rect(device.locator('[data-slot="0"]')), second = await rect(device.locator('[data-slot="1"]'));
      assert.ok(first && second && first.x < second.x, "physical screen grid is unchanged");
      const zoom = view.locator(".zoom-pill");
      await stable(zoom);
      const zoomRect = await rect(zoom), paneRect = await rect(view.locator(".screen-shell > .pane"));
      assert.ok(zoomRect.x >= paneRect.x - 1 && zoomRect.x + zoomRect.width <= paneRect.x + paneRect.width + 1, "zoom control stays entirely inside the pane");
      const reset = view.locator("#zoom-reset");
      const originalZoom = await reset.innerText();
      await view.locator("#zoom-in").click();
      assert.notEqual(await reset.innerText(), originalZoom, "zoom in works in either direction");
      await reset.click();
      assert.equal(await reset.innerText(), originalZoom);
      await view.screenshot({ path: resolve(output, dir + "-desktop.png"), fullPage: true });
      await view.locator(".page-head .page-title").first().click();
      const drawer = view.locator(".screen-shell > .drawer");
      await stable(drawer);
      const dr = await rect(drawer), pane = await rect(view.locator(".screen-shell > .pane"));
      assert.ok(dir === "rtl" ? dr.x <= pane.x : dr.x >= pane.x, "inspector is on the expected side");
      const dEdge = drawer.locator(".drawer-resize"), dWidth = await width(drawer);
      await dEdge.focus(); await dEdge.press(dir === "rtl" ? "ArrowRight" : "ArrowLeft");
      await view.waitForTimeout(320);
      assert.ok(await width(drawer) > dWidth + 5, "physical arrow widens inspector");
      await view.screenshot({ path: resolve(output, dir + "-inspector.png"), fullPage: true });
      console.log("PASS desktop", locale);
    } catch (error) {
      await view.screenshot({ path: resolve(output, dir + "-failure.png"), fullPage: true }).catch(() => {});
      throw error;
    } finally { await context.close(); }
  }
  // The square 480x480 screen's editor preview uses the same physical grid and independently directed tile labels.
  {
    const { context, view } = await newPage("he-IL", { width: 1440, height: 900 }, "small");
    try {
      const device = view.locator(".device").first();
      await stable(device);
      const bounds = await rect(device);
      assert.ok(Math.abs(bounds.width - bounds.height) < 3, "the small board has a square preview");
      const first = device.locator('[data-tile-id="small-ac"]'), second = device.locator('[data-tile-id="small-boiler"]');
      await stable(first); await stable(second);
      assert.ok((await rect(first)).x < (await rect(second)).x, "the small board retains physical tile order");
      for (const [tile, name] of [[first, "מזגן AC 2"], [second, "דוד (12:30)"]]) {
        const label = tile.locator(".nm .marquee").first();
        assert.equal(await label.getAttribute("dir"), "rtl");
        assert.equal(await label.locator(".marquee-text").innerText(), name);
      }
      await view.screenshot({ path: resolve(output, "rtl-guition-4-inch.png"), fullPage: true });
      console.log("PASS Guition 4-inch synthetic screen");
    } catch (error) {
      await view.screenshot({ path: resolve(output, "small-failure.png"), fullPage: true }).catch(() => {});
      throw error;
    } finally { await context.close(); }
  }
  const { context, view } = await newPage("he-IL", { width: 390, height: 844 });
  try {
    await stable(view.locator("#phone-menu"));
    assert.equal(await view.locator("html").getAttribute("dir"), "rtl");
    await view.locator("#phone-menu").click();
    const sheet = view.locator(".side.sheet.open");
    await stable(sheet);
    const bounds = await rect(sheet);
    assert.ok(Math.abs(bounds.x + bounds.width - 390) < 3, "phone sheet opens from the right");
    await view.screenshot({ path: resolve(output, "rtl-phone.png"), fullPage: true });
    console.log("PASS phone he-IL");
  } catch (error) {
    await view.screenshot({ path: resolve(output, "phone-failure.png"), fullPage: true }).catch(() => {});
    throw error;
  } finally { await context.close(); }
} finally {
  await browser?.close();
  await new Promise(resolve => server.close(resolve));
}
