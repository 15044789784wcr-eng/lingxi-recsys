// Capture hero / #demo / #research sections from the live service via CDP.
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const URL = "http://127.0.0.1:8022/";
const PORT = 9333;
const OUT = "C:\\Users\\15044\\Documents\\deepseek-harness\\default-workspace\\lingxi-recsys\\report\\shots";
const W = 1440, H = 900;

const chrome = spawn(CHROME, [
  "--headless=new", `--remote-debugging-port=${PORT}`,
  `--window-size=${W},${H}`, "--hide-scrollbars", "--disable-gpu",
  "--no-first-run", "--no-default-browser-check", "--user-data-dir=" + OUT + "\\profile",
  "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function getTarget() {
  for (let i = 0; i < 40; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json`);
      const list = await res.json();
      const page = list.find(t => t.type === "page");
      if (page) return page.webSocketDebuggerUrl;
    } catch {}
    await sleep(250);
  }
  throw new Error("no debug target");
}

let seq = 0;
const pending = new Map();
function send(ws, method, params = {}) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function main() {
  const wsUrl = await getTarget();
  const ws = new WebSocket(wsUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.onmessage = (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) {
      const p = pending.get(m.id); pending.delete(m.id);
      if (m.error) p.reject(new Error(m.error.message)); else p.resolve(m.result);
    }
  };
  await send(ws, "Page.enable");
  await send(ws, "Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await send(ws, "Page.navigate", { url: URL });
  // wait for demo meta to show live data (not "加载中…")
  for (let i = 0; i < 40; i++) {
    await sleep(500);
    const r = await send(ws, "Runtime.evaluate", { expression: `document.getElementById("demo-meta")?.textContent || ""`, returnByValue: true });
    if (r.result.value && !r.result.value.includes("加载中") && r.result.value.includes("数据")) break;
  }
  await sleep(1500);

  const sections = [
    ["home", ".hero"],
    ["demo", "#demo"],
    ["research", "#research"],
  ];
  for (const [name, sel] of sections) {
    // scroll section into view so entrance animations fire
    await send(ws, "Runtime.evaluate", { expression: `(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(e) e.scrollIntoView({block:"start"}); return !!e;})()`, returnByValue: true });
    await sleep(1600);
    const rect = await send(ws, "Runtime.evaluate", {
      expression: `(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return null; const r=e.getBoundingClientRect(); return {x:r.left+window.scrollX, y:r.top+window.scrollY, w:r.width, h:r.height};})()`,
      returnByValue: true,
    });
    const rr = rect.result.value;
    if (!rr) { console.log("MISS", name, sel); continue; }
    const clip = { x: Math.max(0, rr.x), y: Math.max(0, rr.y), width: Math.min(W, rr.w), height: Math.min(H * 3, rr.h), scale: 1 };
    const shot = await send(ws, "Page.captureScreenshot", { format: "png", clip, captureBeyondViewport: true });
    writeFileSync(`${OUT}\\${name}.png`, Buffer.from(shot.data, "base64"));
    console.log("saved", name, Math.round(rr.w) + "x" + Math.round(rr.h), "clip", Math.round(clip.width) + "x" + Math.round(clip.height));
  }
  ws.close();
  chrome.kill();
  process.exit(0);
}
main().catch(e => { console.error("ERR", e); chrome.kill(); process.exit(1); });
