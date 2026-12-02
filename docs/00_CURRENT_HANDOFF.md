# DoDA Workbench — Current Handoff

Updated: 2026-10-16 EDT, approximately 16:03. Supersedes the v136-only prepared handoff and stale v130-open Project uploads. This update records an existing native persistence path and successful bounded runtime verification; it does not authorize another implementation task.

## Repository identity and authority

- Mod / Workbench: `E:\Dev\uzdoom_src\doda-core`, branch `feature/workbench-data-bridge`, last reported HEAD `78ad68769931ae6bc9c5edbd590d068ee030c915`.
- Native engine: `E:\Dev\uzdoom_src\uzdoom-official`, branch `doda/strategic-core-v0`, last reported HEAD `aecd1f1b1a1aca20070d5654ad8365eb8b6c4440`.
- User executable: `E:\Dev\uzdoom_src\uzdoom-build\uzdoom.exe`. Exact binary-to-current-native-commit provenance has not been established.
- Workbench module: `tools/doda_content_workbench`; authored CSVs: `data_authoring/source`.
- Recorded mod AGENTS.md SHA256: `DB55CEADCB6A8E648A469423C221B5F7445E0A70DCB84B1D0BDE1A8ADF34B071`.
- Native root/ancestor AGENTS.md files were absent at the 15:39 identity check; recheck applicable/nested rules before future work.
- Latest local source/command output/runtime logs/user acceptance override stale Project uploads or connected snapshots. Confirm branch/root/hash independently for each repository before a patch. A scoped clean status is not a whole-tree cleanliness assertion.

## Current completion state

The planned editor conversions through v134 and v136 freshness safeguard are CLOSED for their agreed criteria. v136 passed 73 staged and installed focused tests (41 new), all 1,433 full tests, and all three manual GUI checks, no failures/errors/skips. At 15:09, all three v136 source hashes and 64 CSV hashes/inventory matched; zero non-generated protected differences; 191 protected files unchanged. No closeout test rerun occurred.

Current v136 source hashes (relative to Workbench):

- `doda_export_freshness.py`: `A7C15FF6A168F425727CD0941C7A0FAF4B4E546CFB14E98A7F6DB5B9C5FDC4DB`.
- `doda_content_gui.py`: `1826638F4EE262FBF4DEF302A398C00DB6E56ADD401805B3BF5AE641BB81AEC0`.
- `tests/test_export_freshness_v136.py`: `FE2A2BFFB9545D12468E2AD16190DE376C36704B6CF27106470FECCDCDB84D79`.

Separate native persistence inspection and fixture-level runtime save/load verification are now COMPLETE. Existing owner, schema, and save/load hooks were found; no native patch or new build was needed. No additional test/probe is required merely to document this success.

## Preserve the Workbench contract

- Apply/Delete modify drafts; Save to Source is explicit and separate.
- Preserve immutable identity, mixed values, deliberate-field tracking, atomic rejection, selection identity, pending edits, source/dependency guards, verified backups, and established refresh/close/project-switch protection.
- Facilities retains capacity/reference checks; Tracks retains facility references; Flavor retains editable Category and multiline/Unicode content; Enum retains compound identity, group filtering, editable new identities, and nonnegative sort order including zero.
- Freshness helper reads saved files, not draft objects. It separately reports Department export versus saved CSV/manifest/JSON and Catalog vs JSON. Preserve CURRENT/STALE/MISSING/UNVERIFIED semantics.
- PK3 BUILT means presence only, not archive integrity or gameplay readiness. Freshness warnings do not auto-export/regenerate. Preserve existing catalog checker API and Export All ordering.

## Data bridge correction and current artifacts

An old department export held OCCULT_RESPONSE/OCCULT_RESPONSE global staffing 0/1/2 while saved source was 1/1/2; effective facility override already yielded 1/2/2. The approved generated-only refresh corrected the baseline without changing source/CSV or generator/renderer logic. Actual runtime catalog probe confirms fingerprint `ba31545886d7438d`, global 1/1/2 and effective 1/2/2 OVERRIDE. FIELD_RESPONSE remains 1/2/2 INHERITED.

A later apparent Export All changed generated timestamps/bytes. Reconciliation established unchanged network/equipment semantic fingerprints and current manifest hashes; generated ZScript/dump/LANGUAGE stayed unchanged. Do not roll back these artifacts simply to match old byte hashes. Later PK3 archive-entry integrity was not re-executed during closeout.

Generated catalog SHA256: `16376AA9BF7FD202889061947745F34B5FD68B1429EB87ED5E40C1A68DBAB709`.
Department catalog content fingerprint: `ba31545886d7438d8538c5369049bebc88f47d634720bf0f3f8dc6eff1f3eaa7`.
The final v136 report records all current generated hashes and exact reconciliation limits.

## Native personnel/task persistence: do not rebuild what exists

Owner: `DoDASimulation::GetInstance()`, `src/doda/DoDA_Simulation.cpp/.h`. Current schema 4 serializes people, locations, tasks, assignments, strategic minutes, next IDs, and associated record fields. Loading validates temporary records/references before accepting them. Source hash: `298169A8418882D24390B0DE6B9A0F19E7459FBE3D7BBD66302B3F578DC1C9C4`.

Engine hooks: `src/g_game.cpp:2510` writes and `:2215` restores DoDA state. `src/d_main.cpp:3910` and `src/g_level.cpp:506` initialize a new campaign separately. Personnel/assignment snapshots share a revision counter that is bumped after restore; persistent IDs/state, not token equality, are the continuity criteria.

The mod bridge `DoDA/Native/DoDA.zs` and `DoDA/POC/BackgroundSimPOC.zs` were confirmed included/registered. The POC auto-resumes stepping on MAP01 WorldLoaded. Its temporary debug controls and fixture are not a production authoring-driven assignment system. Control automatic stepping when interpreting a future test; no POC modification was made.

### User-supplied runtime evidence

- Log starting 15:48:50: task completes, releases two personnel and removes assignments; save at 480 minutes, live advances to 540, load restores 480 with five people/one task/one location/zero assignments. Later 240-minute completed state reloads repeatedly and retains completion.
- Log starting 15:59:30: save at 60 minutes/25 percent, advance to 120/50 percent, load twice to 60 with two assignments, then advance again to 120/50 percent, status 1.

Both are `log-snapshot.txt` uploads and must be distinguished by start time/content. These prove bounded active/completed restoration, repeat loading, and post-load progression for the observed fixture. They do not establish all-field/ID-by-ID save-payload equality, invalid-save/migration coverage, broad gameplay validity, or exact executable-to-commit provenance. No save archive payloads were supplied to the assistant. No native automated suite or build was run in this slice.

The native build cache under E: still records C: Debug/Ninja source/build paths; the C: source directory was absent and the E: source root confirmed. Do not reconfigure/relocate/rebuild merely to tidy that metadata. Confirm native build workflow and authority separately if an actual engine change is approved later.

## Evidence and remaining limitations

See current checkpoint and separate final v136 and persistence reports for evidence pointers/hashes.

- v136 evidence: `generated/_tests_tmp/v136_run_20261016_145259_483d9aba`; installed record SHA256 `86178779902FA922DE2675A9502642F84D3235CCDB7A5004AD3A7A5207A9E8FE`; test log SHA256 `EC9C9E5788326FA6E58B12B4DDDF1979D96112DD8BD9708A7E14821584AF91F2`.
- Three earlier FOIMS-X visual-pane checks remain unconfirmed. Do not conflate persistence/catalog log success with visual acceptance.
- Interactive editor Save to Source/backup-dialog acceptance remains outside the earlier draft-only GUI checklists.
- Existing incomplete-draft warnings and four cosmetic Enum status/delete strings remain recorded, not fixed.
- Do not claim tests absent from the narrow native filename inventory are absent everywhere.

## Operating rules and next action

Work in small source-confirmed steps. Prefer one complete PowerShell 5.1/ISE block. Embedded Python should use stdin or a verified runner file rather than unescaped native `-c` quoting. No Python installers without explicit approval. Preserve working editors, saves, authored data, bytecode, unrelated systems, and all uncommitted/untracked work. Use confirmed anchors/hashes/backups, staged validation, and clear failure behavior; do not replay old installers on installed source.

Keep Workbench tests, native builds, script parsing, runtime logs, and user GUI observations distinct. Do not expand into engine code, ZScript, simulation rules, assets, wiki, repository cleanup, build reconfiguration, or persistent-data deletion without explicit scope. Do not change branches/history/index, commit, push, or synchronize by implication. External connector writes require resolved confirmation.

Prepared current documents and reports are output deliverables only: they do not automatically replace local files, active Project files, or GitHub content. Replace the stale current Project documents with these versions and keep one current handoff/checkpoint; keep bulk logs/historical captures outside the active Project. Report-only publication is a separate operation, not already performed. Recheck actual local/remote Git state before any publication; do not infer publication from a commit message alone.

The bounded persistence investigation is finished without a patch. Select and explicitly scope a new implementation goal if requested; do not propose another serializer or generic save/load probe merely because earlier planning called persistence a future phase. If asked to stand by, stop.
