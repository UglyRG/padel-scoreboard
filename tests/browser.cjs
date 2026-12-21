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
from secrets import randbelow
from threading import Thread
from waitress import create_server
from scoreboard.main import hash_pin
from scoreboard.owner import Owner, initialize
from scoreboard.web import create_app
from scoreboard.power import simulate
with TemporaryDirectory() as tmp:
    path = Path(tmp)/"test.sqlite"
    secret = f"0{randbelow(1000):03d}"
    initialize(path, hash_pin(secret))
    owner = Owner(path)
    server = create_server(create_app(owner, shutdown=simulate), host="127.0.0.1", port=0)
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
      assert.equal(await page.getAttribute("#password","inputmode"),"numeric");
      assert.equal(await page.getAttribute("#password","maxlength"),"4");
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
    await a.context().setOffline(true);
    await a.getByText("Disconnected", {exact:true}).waitFor();
    for (const id of ["blue","orange","undo"]) assert(await a.isDisabled("#"+id));
    await a.context().setOffline(false);
    await a.waitForFunction(()=>!document.querySelector("#undo").disabled);
    assert.match(await a.innerText("#summary"), /15–0 points/);
    // Drop the first reply after the server commits. Retrying must score once.
    let attempts=0;
    await a.route("**/api/point", async route=>{
      if(++attempts===1){
        const reply=await route.fetch();
        assert.equal(reply.status(),200);
        await route.abort();
      } else await route.continue();
    });
    await a.click("#orange");
    await a.getByText(/15–15 points/).waitFor();
    assert.equal(attempts,2);
    await a.unroute("**/api/point");
    await a.click("#undo");
    await a.getByText(/15–0 points/).waitFor();
    console.log("Reconnect, offline control lock, lost reply, single point and undo passed.");
    await a.click("#undo");
    await b.getByText(/0–0 points/).waitFor({timeout:2000});
    for(const page of [a,b]){
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    await a.click("#logout");
    await a.waitForSelector("#password");
    assert(!await a.isVisible("#shutdown"));
    let shutdownRequests = 0;
    b.on("request", r=>{if(r.url().endsWith("/api/shutdown")) shutdownRequests++});
    b.removeAllListeners("dialog");
    b.once("dialog", d=>d.dismiss());
    await b.click("#shutdown");
    assert.equal(shutdownRequests,0);
    b.once("dialog", d=>d.accept());
    await b.route("**/api/shutdown", async route=>{
      assert.equal((await route.fetch()).status(),200);
      await route.abort();
    });
    await b.click("#shutdown");
    await b.getByText(/Shutdown simulated/).waitFor();
    assert(!await b.isVisible("#controls"));
    await b.waitForFunction(()=>!document.getElementById("matrix").getContext("2d")
      .getImageData(0,0,64,32).data.some((v,i)=>i%4!==3 && v));
    assert.equal(shutdownRequests,1);
    console.log("Simulated shutdown passed with cancellation, lost reply, lock and clear.");
    assert.deepEqual(errors,[]);
    console.log("Two sessions passed: login, new match, score, synchronization, threshold, undo, widths, local assets, logout.");
  } finally {
    if(browser) await browser.close();
    server.stdin.end("\n");
  }
}
run().catch(err=>{console.error(err); process.exitCode=1});
