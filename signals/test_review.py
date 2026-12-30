# SPDX-FileCopyrightText: 2026 Hitesh Soliwal and Contributors to the Synexia Project
# SPDX-License-Identifier: Apache-2.0
"""Optional maintainer checks. Compile ChromeLLM's standalone signals.sources first."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import subprocess
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FIXTURE = "ca8b188b01c32be4f29afeeff733a65fb00366dbfc9ac02ae88ca555c168179d"
DEFAULT = [["build", "BUILD FAILURE"], ["docs", "broken link"]]
B = "BUILD FAILURE"
D = "broken link"


def require(test, scope):
    if not test:
        raise AssertionError(scope)


def download(page, selector):
    with page.expect_download() as item:
        page.click("#" + selector)
    return item.value.path().read_bytes()


def wait_ready(page):
    page.wait_for_selector("#report:enabled")


def check_ui(page, fixture):
    wait_ready(page)
    demo = json.loads(download(page, "report"))
    require((demo["groups"], demo["occurrences"], demo["selected"]) == (5, 6, "build"), "example")
    for width in (1280, 390, 320):
        page.set_viewport_size({"width": width, "height": 850})
        require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "layout")
    page.click("#help")
    page.click("#check")
    page.get_by_text("All 5 examples matched", exact=False).wait_for()
    page.click("#close")
    require(json.loads(download(page, "report")) == demo, "self-check preserves inputs")
    rules = download(page, "save")
    require(json.loads(rules) == dict(rule="unique-literal-majority-v1", pairs=DEFAULT, veto=None), "profile")
    page.set_input_files("#picker", fixture)
    wait_ready(page)
    report = download(page, "report")
    ledger = download(page, "ledger")
    require(json.loads(report)["sha256"] == sha256(ledger).hexdigest() == FIXTURE, "fixture")
    require(all(s not in report+ledger for s in (fixture.name.encode(), B.encode(), D.encode())), "privacy")
    page.click(".source summary")
    require("Line 2" in page.locator("#list").inner_text(), "line drill-down")
    page.fill("#veto", "Checking")
    wait_ready(page)
    require(json.loads(download(page, "report"))["reason"] == "MANDATORY_HOLD", "veto")
    page.click(".replay summary")
    page.fill("#expected", "0" * 64)
    wait_ready(page)
    stale = json.loads(download(page, "report"))
    require(stale["reason"] == "STALE_INPUT" and stale["expectedSha256"] == "0" * 64
            and stale["expectedSha256"] != stale["sha256"] and page.is_disabled("#ledger"), "stale evidence")
    page.fill("#expected", "1" * 64)
    wait_ready(page)
    require(json.loads(download(page, "report"))["expectedSha256"] == "1" * 64, "changed replay pin")
    page.fill("#expected", FIXTURE)
    page.set_input_files("#profile", dict(name="my.json", mimeType="application/json", buffer=rules))
    wait_ready(page)
    require(download(page, "report") == report, "profile round trip")
    for malformed in (b'{"rule":5}', b'\\xff',
                      rules.replace(b'"veto": null', b'"veto":"STOP","veto":null'),
                      rules.replace(b'"veto": null', b'"veto":"STOP","\\\\u0076eto":null')):
        page.set_input_files("#profile", dict(name="bad.json", mimeType="application/json", buffer=malformed))
        page.wait_for_selector("#resume")
        require(page.is_disabled("#report") and page.is_disabled("#ledger"), "rejected rules stop export")
        page.click("#resume")
        wait_ready(page)
        require(download(page, "report") == report, "explicitly resume retained rules")
    page.set_input_files("#picker", dict(name="large", mimeType="text/plain", buffer=b"x"*(2**20+1)))
    page.wait_for_selector("#resume")
    require(page.is_disabled("#report") and page.is_disabled("#ledger"), "oversized batch stops export")
    page.click("#resume")
    wait_ready(page)
    require(download(page, "report") == report, "restore previous batch")
    page.fill("#expected", "")
    page.click("#add")
    page.wait_for_selector("#notice")
    require(page.is_disabled("#report") and page.is_disabled("#ledger"), "incomplete rule")
    page.get_by_role("button", name="Remove template 3").click()
    wait_ready(page)
    page.click("#clear")
    require(page.is_disabled("#report"), "clear")
    page.click("#paste")
    page.fill("#input", "<i>Example</i>\n"+D)
    page.click("#confirm")
    wait_ready(page)
    page.click(".source summary")
    require(page.locator("#winner").inner_text() == "docs" and page.locator("#list i").count() == 0, "paste")
    page.get_by_role("button", name="Remove source 1").click()
    page.evaluate("""() => {
        const dt = new DataTransfer();
        dt.items.add(new File(["BUILD FAILURE"],"dropped.txt"));
        document.dispatchEvent(new DragEvent("drop",{dataTransfer:dt}));
    }""")
    wait_ready(page)
    require(page.locator("#winner").inner_text() == "build", "drop")
    for data in (b"\xff", b"\x00", b"x"*(2**20+1)):
        page.click("#clear")
        page.set_input_files("#picker", dict(name="bad.txt", mimeType="text/plain", buffer=data))
        page.wait_for_selector("#notice")
        require(page.is_disabled("#report") and page.is_disabled("#ledger"), "invalid source")
    page.evaluate("""() => {
        const file = new File(["BUILD FAILURE"],"slow.txt");
        const original = file.arrayBuffer.bind(file);
        file.arrayBuffer = async () => {
            await new Promise(resolve=>setTimeout(resolve,400));
            return original();
        };
        append([file]);
    }""")
    page.wait_for_timeout(200)
    page.click("#clear")
    page.wait_for_timeout(480)
    require(page.is_disabled("#ledger") and page.locator("#winner").inner_text() == "Add sources", "stale work")
    rejects = page.evaluate("""() => {
        const tiny = new File(["x"],"same"), big = new File([new Uint8Array(1<<20)],"big");
        return [
          ()=>limits(Array(129).fill(tiny)), ()=>limits(Array(17).fill(big)),
          ()=>validate([["a","x"],["a","y"]],null), ()=>validate([["a","x"],["b","x"]],null),
          ()=>validate([["a","x"],["b","  "]],null), ()=>validate([["a","x"],["-b","y"]],null),
          ()=>validate([["a","x"],["b","y"]],"--v"), ()=>validate([["a","x"],["b","z".repeat(257)]],null)
        ].filter(fn=>{try{fn();return false;}catch(e){return e instanceof InputError;}}).length;
    }""")
    require(rejects == 8, "input bounds")
    return ledger


def check_exchange(page, standalone, scratch):
    path = scratch / "saved rules.json"
    fixture = standalone / "examples/failed-build.txt"

    def java(*args):
        return subprocess.run(["java", "@signals.args", *args], cwd=standalone, capture_output=True,
                              check=True, timeout=30).stdout

    # The browser export is read unchanged by Java, including a non-ASCII, punctuation-heavy term.
    page.set_input_files("#picker", fixture)
    page.fill("#veto", "Compilation failed")
    page.get_by_label("Exact phrase 2", exact=True).fill('💡: "quoted" \\ path')
    wait_ready(page)
    path.write_bytes(download(page, "save"))
    require(json.loads(java("--rules", str(path), "--", str(fixture))) == json.loads(download(page, "report")),
            "browser profile to Java")
    require(java("--ledger", "--rules", str(path), "--", str(fixture)) == download(page, "ledger"),
            "browser profile ledger")
    long_term = "x"*115 + "🔥" + "y"*137 + "Z"
    exported = java("--export-rules", "Unresolved="+long_term, '10=a:"b"\\c', "2=abc")
    page.set_input_files("#profile", dict(name="shared.json", mimeType="application/json", buffer=exported))
    wait_ready(page)
    require(json.loads(download(page, "save")) == json.loads(exported), "Java profile to browser")
    page.click("#clear")
    page.set_input_files("#picker", dict(name="long", mimeType="text/plain", buffer=long_term.encode()))
    wait_ready(page)
    page.click(".source summary")
    require(long_term in page.locator("#list pre").inner_text(), "complete literal visible")
    require(page.locator("#winner").inner_text() == "Unresolved"
            and "Unresolved sources" in page.locator("#bars").inner_text(), "separate aggregate")
    page.click("#clear")
    page.reload()
    wait_ready(page)


def vectors(fixture, count):
    yield [fixture.read_text(encoding="utf-8")], DEFAULT, None, FIXTURE
    yield [B, B, D], DEFAULT, None, ""
    yield ["", B+D, "a"], DEFAULT, None, ""
    yield [B, B+"2", "?"], DEFAULT, None, ""
    yield [B, "stop", B+"2", "stop"], DEFAULT, "stop", ""
    yield [B, D+" stop"], DEFAULT, "stop", "0"*64
    yield ["\ufeff\rक\r\n🔥", "x\n🔥", "x🔥"], [["2", "🔥"], ["10", "क"], ["__proto__", "zz"]], None, ""
    yield ['a\\b\tc"d', "\ufeff#"], [["constructor", 'a\\b\tc"d'], ["Z", "\ufeff"]], None, ""
    yield ["one\r\n"+D, B, "three"+D], DEFAULT, None, ""
    yield ["three"+D, B, "one\r\n"+D], DEFAULT, None, ""
    yield [B+str(i) for i in range(128)], DEFAULT, None, ""
    yield ["#24#"], [[str(i), "#"+str(i)+"#"] for i in range(32)], None, ""
    yield ["x"*(2**20-len(B))+B], DEFAULT, None, ""
    rng = random.Random(20261230)
    for _ in range(count):
        docs = [str(i)+rng.choice(["\r", "\n", "\r\n"])+rng.choice([B, D, B+D, B, "?", "stop"])
                for i in range(rng.randint(1, 11))]
        docs += rng.choices(docs, k=rng.randrange(4))
        rng.shuffle(docs)
        yield docs, DEFAULT, rng.choice([None, "stop"]), ""


def parity(page, standalone, scratch, count):
    fixture = standalone / "examples/failed-build.txt"
    ledger = check_ui(page, fixture)
    check_exchange(page, standalone, scratch)
    command = ["java", "-cp", "target/text-signals", "io.synexia.chromellm.standalone.SignalChoiceMain"]
    check = subprocess.run(command, input=ledger, cwd=standalone, capture_output=True, check=True, timeout=30)
    require(json.loads(check.stdout)["selected"] == "build", "Java reads the downloaded ledger")
    reasons = Counter()
    chain = sha256()
    original = None
    for case, (texts, pairs, veto, expected) in enumerate(vectors(fixture, count)):
        got = page.evaluate("""async ([texts,pairs,veto,expected]) => {
            const files = texts.map((s,i)=>new File([s],String(i)));
            const {report,ledger} = await review(files,validate(pairs,veto),expected);
            return [JSON.stringify(report),ledger];
        }""", [texts, pairs, veto, expected])
        args = (["--veto", veto] if veto else []) + [key+"="+term for key,term in pairs] + ["--"]
        for i, source in enumerate(texts):
            path = scratch / ("file"+str(i))
            path.write_bytes(source.encode("utf-8"))
            args.append(str(path))

        def java(*options):
            return subprocess.run(["java", "@signals.args", *options, *args], cwd=standalone, capture_output=True,
                                  check=True, timeout=75).stdout

        oracle = json.loads(java("--sha256", expected) if expected else java())
        # Replay the exact same evidence through the portable profile in every case.
        profile = scratch / "profile.json"
        profile.write_text(json.dumps(dict(rule="unique-literal-majority-v1", pairs=pairs, veto=veto)),
                           encoding="utf-8")
        replay = (["--sha256", expected] if expected else []) + ["--rules", str(profile)] + args[args.index("--"):]
        profile_result = subprocess.run(["java", "@signals.args", *replay], cwd=standalone, capture_output=True,
                                        check=True, timeout=75)
        require(json.loads(profile_result.stdout) == oracle, "shared profile "+str(case))
        require(json.loads(got[0]) == oracle, "report "+str(case))
        require(got[1].encode() == java("--ledger"), "ledger "+str(case))
        require(sha256(got[1].encode()).hexdigest() == oracle["sha256"], "digest "+str(case))
        if case == 8:
            original = got[1]
        if case == 9:
            require(got[1] == original, "permutation")
        reasons[oracle["reason"]] += 1
        chain.update(bytes.fromhex(oracle["sha256"]))
    return {"cases": sum(reasons.values()), "reasons": reasons, "chain": chain.hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("standalone", type=Path)
    parser.add_argument("--browser", type=Path)
    parser.add_argument("--html", type=Path, default=HERE / "SignalReview.html")
    parser.add_argument("--random", type=int, default=24)
    args = parser.parse_args()
    errors, remote = [], []
    with sync_playwright() as engine, TemporaryDirectory() as tmp:
        browser = engine.chromium.launch(executable_path=str(args.browser.resolve()) if args.browser else None)
        page = browser.new_page(offline=True, accept_downloads=True)
        page.set_default_timeout(7000)
        page.on("pageerror", lambda err: errors.append(type(err).__name__))
        page.on("request", lambda req: remote.append(1) if req.url.startswith(("http:", "https:")) else None)
        page.goto(args.html.resolve().as_uri())
        result = parity(page, args.standalone.resolve(), Path(tmp).resolve(), args.random)
        require(not errors and not remote, "unexpected browser errors or HTTP(S) requests")
        print(json.dumps(dict(result, chromium=browser.version, html=sha256(args.html.read_bytes()).hexdigest(),
                              http=len(remote), pageErrors=len(errors), ui="PASS"), sort_keys=True))
        browser.close()


if __name__ == "__main__":
    main()
