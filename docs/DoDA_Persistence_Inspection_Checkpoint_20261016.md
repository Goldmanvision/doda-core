# DoDA Personnel/Task Persistence — Inspection and Runtime Verification

Prepared: 2026-10-16 EDT, after the supplied 15:59:30 runtime log and its review at approximately 16:01. This is a separate verification slice after v136, not a native implementation patch or a new Workbench test run.

## Result

The bounded investigation and fixture-level runtime save/load verification are complete. The existing native owner and serialization hooks were identified. Supplied game logs demonstrate both completed-state restoration and an in-progress restoration retaining two assignment records, repeated loading, and continued progress after restoration. No native persistence defect was demonstrated; no serializer replacement, patch, build, or additional gameplay probe is indicated for this bounded result.

Source inspection was user-run and read-only. Runtime experiments were user-run. The assistant reviewed the supplied source output and logs; it did not directly execute the game or inspect save files.

## Separate repositories and executable

| Role | Exact path | Last reported branch / HEAD |
|---|---|---|
| Mod / Workbench | `E:\Dev\uzdoom_src\doda-core` | `feature/workbench-data-bridge` / `78ad68769931ae6bc9c5edbd590d068ee030c915` |
| Native engine source | `E:\Dev\uzdoom_src\uzdoom-official` | `doda/strategic-core-v0` / `aecd1f1b1a1aca20070d5654ad8365eb8b6c4440` |
| User-specified executable | `E:\Dev\uzdoom_src\uzdoom-build\uzdoom.exe` | Exact build-to-current-source-commit provenance not established |

The mod repository contains the ZScript bridge, not tracked C++ implementation. The engine repository was separately confirmed with its own Git root, CMakeLists.txt, src, and cmake directory. No root/ancestor AGENTS.md files were found at the native candidate during the 15:39 identity check; the bounded source inspections did not report nested-rule stops. Recheck applicable rules before future changes.

The inspected build cache was `E:/Dev/uzdoom_src/uzdoom-build/CMakeCache.txt`, SHA256 `2B659E5A067DB5E86594BCA899A3FA5FC2CFCDD374BEA17238F4A5FB1E9260CA`. It records Debug, Ninja, and source/build paths on C:. The recorded C: source directory was absent; the E: counterpart exists. The cache was not edited and the build was not reconfigured. This mismatch is not proof of an engine defect or proof that the executable was built from the inspected HEAD.

## Source-confirmed ownership and persistence

- `DoDASimulation::GetInstance()` is the native singleton owner.
- State includes strategic minutes, next person/task/assignment/location IDs, people, locations, tasks, and assignments.
- Current `DODA_SAVE_SCHEMA_VERSION` is 4.
- The inspected serializer writes IDs, cross-links, task status/progress, person skill/workload/status/fatigue, location data, assignment cost, and next-ID counters.
- Load uses temporary containers, required-field/schema/size checks, ID/range/reference checks, and status/cross-link validation before moving accepted data into the owner.
- The read implementation has explicit legacy handling and failure paths. This inspection does not claim exhaustive coverage of every compatibility/error path.
- Engine save hook: `src/g_game.cpp:2510`, `DoDASimulation::GetInstance().Serialize(savegameglobals)`.
- Engine load hook: `src/g_game.cpp:2215`, `DoDASimulation::GetInstance().Serialize(arc)`.
- Separate new-campaign calls: `src/d_main.cpp:3910` and `src/g_level.cpp:506` call `ClearForNewCampaign()`.
- `src/CMakeLists.txt` lists `doda/DoDA_Simulation.cpp`, `doda/DoDA_ZBind.cpp`, and the bridge implementation; this is source registration evidence, not a newly executed native build.
- Person, task, assignment, and location IDs use uint64_t. Personnel and assignment snapshot revisions share the same counter; successful restore bumps that counter. Revision-token equality is not a persistence invariant.
- Native task completion returns assigned personnel to Available, resets their workload, and removes that task's assignment records. A completed-state save with zero assignments is therefore distinct from an active-state save with two assignments.

## Mod-side observability and test-harness caveat

The root zscript translation unit includes the native DoDA declaration and the BackgroundSimPOC, and MAPINFO registers the POC handler. Existing query APIs expose persistent IDs, snapshot revision/time, task status/progress, and assignment records. No new query API was added.

On MAP01, the POC WorldLoaded handler enables automatic strategic stepping, with 60-minute idle steps every five seconds. Pause/control this behavior when interpreting save/load observations so genuine post-load time advancement is not mistaken for failed restoration. Explicit fixture reset is a separate debug action. No test-harness or lifecycle patch was made.

The first bounded include-following capture did not resolve quoted `doda/...` headers beside the .cpp; the later exact `src/doda/...` capture resolved the schema/type evidence. The earlier locator limitation was not a missing-source defect.

## Completed-state runtime evidence

Supplied log identity: `log-snapshot.txt`, starting `2026-10-16 15:48:50`, attachment metadata 24,849 bytes. No file SHA256 is asserted because the original attachment bytes were not separately hashed in this documentation step.

- New campaign initialized five people, one location, one task, two assignments.
- Task progressed through 25/50/75/100 percent. The log explicitly reports completion and two personnel returned to Available before saving.
- A save was made at 480 strategic minutes; live time then advanced to 540 minutes.
- Load reported `Successfully loaded Schema 4 state (1 locations, 5 people, 1 tasks, 0 assignments, 480 minutes)`.
- A later completed-state save at 240 minutes loaded repeatedly with zero assignments. Post-load status retained task 1 at 100 percent, status 2.

This demonstrates a real time rollback and completed-state restoration. Zero assignments in these restorations does not prove assignment loss: completion had already removed them.

## In-progress runtime evidence

Supplied log identity: `log-snapshot.txt`, starting `2026-10-16 15:59:30`, attachment metadata 18,460 bytes. No separately computed file SHA256 is asserted.

| Stage | Observed evidence |
|---|---|
| Before saving | 60 strategic minutes; task 1 at 25 percent, status 1 |
| Saved state | `Game saved.` follows that status |
| Live state advanced | 120 minutes; task 1 at 50 percent, status 1 |
| First load | Schema 4 restored one location, five people, one task, two assignments, 60 minutes |
| Repeated load | Again restored two assignments and 60 minutes |
| Post-load continuation | A further 60-minute step reached 120 minutes and 50 percent, status 1 |

The restore marker appears twice with `2 assignments, 60 minutes`. The post-load 120-minute/50-percent observation supports continuation from the earlier in-progress state. User acceptance of the requested checks was also supplied. This is not merely successful save-file creation or an unchanged-state load.

## Recorded source hashes

Native paths relative to `E:\Dev\uzdoom_src\uzdoom-official`. Hashes were recorded in the 15:42/15:46 local captures, not freshly reread during this document-preparation step.

| File | Recorded SHA256 |
|---|---|
| `src/doda/DoDA_Simulation.cpp` | `298169A8418882D24390B0DE6B9A0F19E7459FBE3D7BBD66302B3F578DC1C9C4` |
| `src/doda/DoDA_Simulation.h` | `7C3BB06F7551254A9CC3CF303852569A7F0D7A0B9F77FDFC2C59A0CE1BB820EE` |
| `src/doda/DoDA_ZBind.cpp` | `314F220899F705C67EC629213E8B3403108AA8AE772FF3AF090F3483ADC53852` |
| `src/doda/DoDA_SaveSchema.h` | `CEBE06C9D7BE3D561C5FD81479B98C61AC6BFAAD23A186C38EDC53AE550D0AF0` |
| `src/doda/DoDA_Types.h` | `C6EB5AE970DEE8AE96F98747F53013EF9542D8417B3A5BC4BE74FA6971BBB0CE` |
| `src/g_game.cpp` | `ECB9E1C2C938F35D120C0862F693A3AE004A77060167E627F9A499396109773F` |
| `src/d_main.cpp` | `38220E7909E4F7D6EFFC599823BD99DA326F86FE2C0AF20A971FC1B74812E162` |
| `src/g_level.cpp` | `CEE2EB648B9FE549A6D3B608C5B38E446BF22EF149927697699F5D752C0E7E2A` |

Mod paths relative to `E:\Dev\uzdoom_src\doda-core`, recorded at 15:22:

| File | Recorded SHA256 |
|---|---|
| `DoDA/Native/DoDA.zs` | `00FB262EBFA4D062DB93ECB145E6A9E873D654E10D4C32C2FA20E503C0AFE9BF` |
| `DoDA/POC/BackgroundSimPOC.zs` | `2F59EC72BAE26FDF4966EE0BA19D92B4DFA9D8FBDC6EB0FB85F540D8C9486EA5` |

Personnel/assignment model and adapter hashes matched their earlier captured versions. The two inspected mod-side files and the three first-capture native files had no scoped status entries at their respective checks; no claim of a clean whole native working tree is made.

## Evidence limits

- No native source edits, new native build, native automated test suite, or new Workbench test run occurred in this slice.
- The existing executable's exact binary-to-inspected-HEAD provenance remains unestablished.
- No two-save globals.json payload extraction, byte-for-byte comparison, or complete ID-by-ID/counter/fatigue comparison was performed by the assistant. Save file names and paths were not supplied.
- Restored assignment counts, schema/time, repeated loading, and progress continuation are runtime-log evidence, not exhaustive validation of every serialized field or edge case.
- No migration matrix, invalid-save matrix, map-transition/cross-campaign persistence guarantee, multiplayer behavior, or broad gameplay readiness is claimed.
- The narrow filename inventory found no dedicated persistence test path beyond the matching schema-header name. That does not prove tests or historical evidence are absent elsewhere.
- Three earlier FOIMS-X visual-pane checks remain separately unconfirmed. These persistence logs do not close that presentation check.

## Preservation and closeout

The native investigation added no implementation, no schema fields, no hooks, and no new simulation loop. It changed no source, build configuration, Git branches/history/index, or authored CSVs. The user performed the reported gameplay/save/load operations; no save overwrite/deletion actions were performed by the assistant.

v136 remains separately CLOSED: 73 focused tests (41 new), 1,433 full tests, three accepted GUI checks, and reconciled post-manual source/CSV integrity. The native runtime spot-check does not alter those counts or transform them into engine test results.

This document and replacement current Project documents are prepared output deliverables. They are not automatically written to either local repository, uploaded into the active Project, or published to GitHub. Any report-only publication remains a separate confirmed write. No additional test/probe is needed merely to document this bounded success. Select and explicitly scope the next implementation goal rather than rebuilding existing persistence.
