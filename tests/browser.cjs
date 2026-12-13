// Optional Mac smoke test. Uses a disposable database and a loopback-only server.
const {chromium} = require("playwright");
const {spawn} = require("node:child_process");
const {createInterface} = require("node:readline");
const {once} = require("node:events");
const assert = require("node:assert/strict");
async function run(){
  if (process.argv.length > 2) throw Error("Run without arguments for the local browser test");
  const script = `
from pathlib import Path
from tempfile import TemporaryDirectory
from secrets import token_hex
from threading import Thread
from waitress import create_server
from werkzeug.security import generate_password_hash
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
with TemporaryDirectory() as tmp:
    path = Path(tmp)/"test.sqlite"
    secret = token_hex(16)
    initialize(path, generate_password_hash(secret))
    owner = Owner(path)
    server = create_server(create_app(owner), host="127.0.0.1", port=0)
    Thread(target=server.run,daemon=True).start()
    print(server.effective_port,secret,flush=True)
    input()
    owner.db.close()
`;
  const server = spawn(".venv/bin/python", ["-c", script], {stdio:["pipe","pipe","inherit"]});
  let browser;
  try {
    const lines = createInterface({input:server.stdout});
    const [port,pass] = (await Promise.race([once(lines,"line"),once(server,"exit").then(()=>{throw Error("Server failed")})]))[0].split(" ");
    const url = "http://127.0.0.1:"+port;
    browser = await chromium.launch({channel:"chrome",headless:true});
    const a = await browser.newPage({viewport:{width:375,height:812}});
    const b = await browser.newPage({viewport:{width:320,height:680}});
    const errors = [];
    for(const page of [a,b]){
      page.setDefaultTimeout(5000);
      page.on("pageerror",err=>errors.push(err.message));
      page.on("request",r=>{if(new URL(r.url()).origin!==url) errors.push(r.url())});
      page.on("dialog", d=>d.accept());
      await page.goto(url);
      await page.fill("#password",pass);
      await page.click("#login button");
      await page.waitForSelector("#server");
    }
    await a.selectOption("#server","1");
    await a.click("#new button");
    await a.click("#blue");
    await b.getByText(/15–0 points/).waitFor({timeout:2000});
    await b.selectOption("#threshold","6");
    await a.waitForFunction(()=>document.querySelector("#threshold").value==="6");
    await a.click("#undo");
    await b.getByText(/0–0 points/).waitFor({timeout:2000});
    for(const page of [a,b]){
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    await a.click("#logout");
    await a.waitForSelector("#password");
    assert.deepEqual(errors,[]);
    console.log("Two sessions passed: login, new match, score, synchronization, threshold, undo, widths, local assets, logout.");
  } finally {
    if(browser) await browser.close();
    server.stdin.end("\n");
  }
}
run().catch(err=>{console.error(err); process.exitCode=1});
