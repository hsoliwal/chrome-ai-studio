<!-- SPDX-FileCopyrightText: 2026 Hitesh Soliwal and Contributors to the Synexia Project -->
<!-- SPDX-License-Identifier: Apache-2.0 -->
# Signal Review

Download [SignalReview.html](SignalReview.html) with **Download raw file** on GitHub. Open the saved file in a current browser with JavaScript and Web Crypto enabled. It runs locally without an account, paid API, model, Java installation or build step. You can pass along the HTML file by itself. Its source and Apache 2.0 license are inside.

## Try it in a minute

1. Start with the example. Six files give five distinct sources. Three vote for `build`, one votes for `docs` and one has no match. Expand the copy to see why it adds no vote.
2. Type `pending` into **Hold if present**. The file containing that phrase stops selection even with a majority. Clear the phrase to restore the candidate.
3. Choose files, drop files or paste text. Your first real input replaces the example sources. Type an ID and an exact phrase for each template. You can use the same workflow for a bug, documentation change or proposal. For example, use the three distinct phrases `[bug]`, `[docs]` and `[proposal]` if your project already marks records that way.
4. **Save rules** downloads the IDs, phrases and optional hold phrase. **Load rules** reuses that file for another review. Save your work before closing. The tool has no auto-save.
5. Expand **Distances and fingerprints**. Keep the ledger SHA-256 alongside your inputs and saved rules. Paste it into **Check a prior result** to detect changed bytes, rules or copy counts. Reordering the inputs preserves the ledger. Report ordinals follow the current input order.

**How it works → Run offline checks** compares five built-in examples with recorded Java decisions and fingerprints. This tests a few behaviors. It cannot authenticate a copy or establish whether a claim is true.

## Share one rule set with the Java command

Use **Save rules** here. From the [pinned Java standalone directory](https://github.com/hsoliwal/ChromeLLM/tree/db82a6c4cc01a15d6b8f8b444e9e109d5c0d4aea/standalone), compile once, then give Java the saved file. Use the same original source bytes in both tools.

```sh
java -m jdk.compiler/com.sun.tools.javac.Main @signals.sources
java "@signals.args" --rules signal-rules.json -- examples/failed-build.txt
```

For the reverse direction, run this example in Command Prompt or a POSIX shell and open the resulting file with **Load rules**. Use a fresh filename for each saved profile.

```sh
java "@signals.args" --export-rules --veto "Compilation failed" "build=BUILD FAILURE" "docs=broken link" > check-rules.json
```

For the example log, the result is a mandatory hold at line 3. Saved profiles accept exactly the fields `rule`, `pairs` and `veto` once each. A profile has a 64 KiB limit and cannot include an expected ledger digest. A changed fingerprint holds the decision. The report retains `expectedSha256` and the observed `sha256`. Ledger export pauses because a raw ledger by itself cannot carry the expected value. Check the inputs before beginning a new comparison.

If a batch exceeds the limits or a rules file is rejected, exports of the decision and ledger pause. Supply a corrected input or choose **Review retained inputs** to reconsider the previous selection. No partial batch is admitted. If an accepted file contains invalid UTF-8 or a binary zero, remove it before proceeding.

## What the comparison means

Every distinct byte sequence has weight one. When a source matches exactly one template, its distance is zero to that template and 1,000 to every other template. No hit or several hits leave the distance unknown in the range 0–1,000. Repetition inside a source adds no weight. The hold phrase applies to every source, including unresolved ones.

The lower bound sums known distances. The upper bound includes the maximum distance for unresolved sources. A candidate must have at least half the sources resolved, a worst-case distance at most 499 per thousand and a strictly smaller upper bound than every other lower bound. Within the 128-source limit, this requires a strict majority of all distinct sources. A mismatched replay fingerprint takes precedence over a hold phrase. Either suppresses selection and bounds. Every result has `writeAuthorized=false`.

Agreement measures the rules you supplied. Near-duplicates with different bytes can still be correlated. Check the original sources before acting. A single source can yield a candidate, even when it is mistaken. Use the [Java comparator](https://github.com/hsoliwal/ChromeLLM/blob/db82a6c4cc01a15d6b8f8b444e9e109d5c0d4aea/standalone/README.md) for independently measured weights and general loss ranges.

## Files and privacy

- Select 1–128 UTF-8 text files, at most 1 MiB each and 16 MiB combined, including copies. Binary zero and invalid UTF-8 stop review. Pasting creates a new source with LF line breaks. Use the original files for byte-level replay.
- Supply 2–32 distinct IDs and distinct, nonblank case-sensitive phrases. IDs accept ASCII letters, digits, dots, underscores and hyphens, up to 128 characters, without a leading hyphen. Phrases are single-line, up to 256 UTF-16 units. The optional hold phrase cannot start with two hyphens. Search is literal. For example, `.*` matches only those two characters.
- **Report** saves JSON with source numbers, hashes, first line numbers, decision, uncertainty bounds when computed and rule fingerprint. **Ledger** saves canonical JSONL for replay, sorted by origin and including copies. The first veto line in the report refers to this ledger, counting the header. The individual source entries refer to lines in each original text.
- File names and snippets stay in the page. Exports can reveal template IDs and recognizable fingerprints. A saved rules file includes the actual phrases. Review them before sharing.

## Reproduce the cross-check

For maintainers only. Use a separate checkout of [ChromeLLM at db82a6c4cc01](https://github.com/hsoliwal/ChromeLLM/tree/db82a6c4cc01a15d6b8f8b444e9e109d5c0d4aea) and a Python environment with Playwright and Chromium. In that checkout's `standalone` directory run the following with JDK 21.

```sh
java -m jdk.compiler/com.sun.tools.javac.Main -Xlint:all -Werror @signals.sources
```

From this directory run the following, substituting the local path. Use `--browser PATH` to select a Chromium binary.

```sh
python3 test_review.py /path/to/ChromeLLM/standalone --random 50
```

The test opens a local file in an offline context, exercises controls and both rule exchange directions, checks that the Java comparator accepts a downloaded ledger, compares parsed report fields and compares exact ledger bytes. The five in-page checks use the first five fixed vectors. Keep the reference revision fixed when testing browser changes.

## Source and reuse

This directory adapts the Apache-2.0 [TextSignalMain](https://github.com/hsoliwal/ChromeLLM/blob/db82a6c4cc01a15d6b8f8b444e9e109d5c0d4aea/standalone/src/main/java/io/synexia/chromellm/standalone/TextSignalMain.java) and [SignalChoiceMain](https://github.com/hsoliwal/ChromeLLM/blob/db82a6c4cc01a15d6b8f8b444e9e109d5c0d4aea/standalone/src/main/java/io/synexia/chromellm/standalone/SignalChoiceMain.java) behavior to browser File, TextDecoder and Web Crypto APIs. The Java project stays independent of browsers. The existing studio page stays independent of this tool. The Apache 2.0 notice covers these new files only. No third-party scripts, remote fonts or model weights are bundled.
