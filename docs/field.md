# Pilot recording checklist

This is an offline workflow. Launch browser page without uploading materials or sending invitations to readers. Organizers must verify language eligibility, voluntary participation, retention period, withdrawal options, accessible parties, and purposes offline. Do not publish identity lists, consent documents, download directories, private pages, or video content in public repositories. Separate approvals are required for recording licenses, internal review, external distribution, and submission to third-party models.

## Select workspace

| study | to the filmer | to the reader | What's the first question to answer? |
| --- | --- | --- | --- |
| Core test | 108 segments available, no filming needed | 18 packages, total 324 judgments | Can a signer recognize the same content? Can a signer distinguish A from B? |
| consecutive number development | 6 actors, 96 clips | 18 packages, total 288 trials | Can zero-initial, repetition, and transposition be distinguished by different reader groups? |
| consecutive number test | another 6 actors, 288 clips | 18 packages, total 864 trials | Can developed-verified phenomena be retained |
| long message development | 9 actors, 84 segments | 27 packages, total 252 trials | Can the complete fact be read out when the target field is identifiable? |
| long message test | another 6 actors, 216 clips | 18 packages, total 648 times | independent content and personnel validation |

The table shows planned quantities. Materials not approved or recovered have no score. Public experiment pages include answers and cannot be given to blind readers. Execute the following commands from the warehouse root directory using a locked Python 3.12 environment; validation requires FFmpeg and ffprobe. Existing directories are not reinitialized.

## 1. Start with existing public tasks

New study runs only the first two lines. When a schedule exists, runs only the third line to refresh status. Reader receives only the HTML assigned to them. Organizer retains `panel.html`, `coordinator.json`, `roster.csv`, and `responses/`.

```bash
.venv/bin/python -m m2m blind private/core-test --split test
.venv/bin/python -m m2m panel private/core-test --init --desk
.venv/bin/python -m m2m panel private/core-test --desk
```

**Determine reading order before assignment. Use independent randomization above. For a study where each pair's three pages cover two sequences with minimal adjacent pairs, use the command below to create a separate study. Subsequently, rename the core test directory to `private/core-test-spaced`. Both arrangements require only 18 packages and 324 judgments. Only one set is distributed; no merging of responses or reordering based on returned results is allowed. Existing studies must retain original directories, assignments, and page order.**

```bash
.venv/bin/python -m m2m blind private/core-test-spaced --split test --space-pairs
.venv/bin/python -m m2m panel private/core-test-spaced --init --desk
```

Expand workbench with "reading order": verify adjacent, one-segment apart, and three-side-ahead counts for each pair. With random spacing, each bundle must have at least 12 segments spaced by at least two segments, and 6–10 segments must have at least one segment in between. Shorter bundles retain all possible random spacing. Bundles of 4 segments must not be adjacent—any such pairing will be exposed. Other length constraints also make positioning easier to guess, see [Reading Order Check](../reports/reading-order.md) Order inside package is bound to distribution page and task summary. This option also applies to continuous numbers or long messages with the `blind` command, separately selected from number content's `--balanced`.

- Download and verify the assignment sheet on the Organizer page, save as `roster.csv` in the same directory. Page refresh does not automatically sync edits back to the browser. First column is study ID. Reader IDs must start with a letter or digit, may include hyphens and underscores, up to 48 characters. Maintain consistent IDs across roles for the same individual. Internal IDs should avoid names, contact information, and institution.
- Verify `qualified`, `unexposed`, `independent`, `consent` row by row and mark `yes` if all conditions are met. No single signer may be assigned to multiple modalities, recording sessions, or reading packages within the same task family. Case sensitivity is ignored. Separate word lists for sign and number recognition; one person may hold both qualifications. Sign vocabulary follows Chinese National Sign Language; number vocabulary follows Taiwan Sign Language. Review by proficient users and members of the Deaf community.
- **Suggest saving the assignment summary before division is complete and before assignment is issued.** The first command, when executed alone, generates a one-time `assignment.json`. It contains the study ID, SHA-256 hashes of each distributed page and the assignment sheet; if package verification was performed, it also includes the corresponding verification summary. Save the value of `assignment.sha256` from the command output to a separate, secure location and reference it via the environment variable `M2M_ASSIGNMENT`. The original table's encoding, line endings, and order are also verified; do not re-export or overwrite after freezing.

```bash
.venv/bin/python -m m2m panel private/core-test --freeze --desk
.venv/bin/python -m m2m panel private/core-test --assignment "${M2M_ASSIGNMENT:?}" --inbox private/core-incoming-01 --desk
.venv/bin/python -m m2m panel private/core-test --assignment "${M2M_ASSIGNMENT:?}" --desk --adjudicate
```

Export JSON pages as-is and place them in a new directory by batch arrival. Only unimported receipts are placed in the `--inbox` directory. All JSON is imported only after structural, random ID, duplicate, complete response, and value validation; source files are not moved or overwritten. If any receipt in the batch fails qualification, consent, independence, missing questions, or ID assignment checks, the entire batch is rejected. Pending reading packages from other batches do not affect this batch. Retain original assignments and receipts for verification; do not retroactively reassign IDs to invalidate reading results. Repeated execution of the same batch will trigger an error. Remove `--inbox` when status verification is needed.

**Boundary of assignment verification.** Saving assignment summary is optional. Existing studies cannot retroactively retrieve pre-assignment records; when continuing original workflow, omit `--freeze` and `--assignment`. If `assignment.json` exists, it is automatically verified against local file each time; to detect deletion or replacement alongside materials, pass `--assignment`. Summary cannot verify actual assignment time or identity. When a participant withdraws, prioritize handling according to prior agreement; stop using original assignment statistics. If changing personnel, initiate a new study, document reasons, and recheck eligibility for unseen items to avoid double-counting.

Conflicts or incomplete recollections: report only status. Open updated `panel.html` after all ready. 3 annotators per segment; majority value requires at least two annotators to agree. Unanswered entries count in accuracy denominator. Fleiss κ only for segments with three annotator responses; list denominator. Report κ only if samples available and expected agreement is not 1. By modality, list majority annotator and system intersections for same-task and full pair. Model counts only independent responses; prefix evidence not counted toward correctness. Different handling for original and frame-aligned inputs; see [Frame-aligned Comparison](video.md).

## 2. Generate separate capture and review pages

Skip the first line when using existing plans. Verify consecutive numbers with `number-audit` against prompt cards and leading zeros, and handle transposition coverage. Do not redraw due to seeing test targets or scores. Save the original plan summary separately. `field-kit` defaults to development materials only and can only write to new directories. Existing pages can be directly checked in read-only mode using the last line.

```bash
.venv/bin/python -m m2m number-plan private/numbers
.venv/bin/python -m m2m number-audit private/numbers
.venv/bin/python -m m2m field-kit private/numbers private/numbers-dev --split dev
.venv/bin/python -m m2m field-kit private/numbers private/numbers-dev --split dev --verify
```

Run `--verify` with the same version used during generation. It recomputes all pages of this subset from the original plan, comparing content and filenames page by page, rejecting extra, missing, replaced, or linked pages. Verify `verified` is true and `pages_sha256` matches the digest saved during generation. Long messages use `private/messages private/messages-dev`. The target on the prompt card is classified as private material.

If a [layered-by-difficult-examples approach](studies.md#another-option-stratify-by-hard-examples) is adopted, specify `--balanced` at the initial generation of the new plan. Change the full text's `private/numbers` and `private/numbers-*` to `private/numbers-balanced` and `private/numbers-balanced-*` respectively. The original plan continues to follow its original path. The two datasets are kept separately.

1. Organizers open `private/numbers-dev/index.html` and assign individual role files from `record/`. Only reviewers access `review.html`. Capturers can manually enable camera upon consent, record with countdown, and replay/download frame by frame. The page does not request microphone. Camera stops when page is hidden; unsaved content may be lost. If camera cannot be enabled from local file, the page can be used as a prompt card and recorded on a separate device.
2. One-shot completion of the target; cues, audio, subtitles, and numbering must not be used as hints. Material must have at least 20 fps and a short side of at least 320 pixels; recommended 30 fps or higher. Preview is for estimation only. Name the selected original clip with a 16-digit number, retaining the original `.mp4`, `.mov`, or `.webm` extension. Do not retain browser-generated duplicate suffixes. Place each episode's original clip in a separate directory, named as shown in the example below.
3. Load original clip in `review.html`, interpret independently, then reveal reference. Verify agreement, visual, and meaning. Each role maps to one signer; different signer between recordings, different signer between episodes. After confirmation, download `review-dev.json`. Bind review results individually to original clip SHA-256 and plan. Retake and re-review upon revision. Export records in batches without overlap; reimport later via `--decisions`.

## 3. Check incoming recordings and inspect flagged frames

First command: only verify.   Second command: pass all three reviews on development split, write to new directory. Decode only from file copies after original clip is approved; never access frames from rejected segments. Original directory remains unchanged. Output: H.264 task, review log, and `receipt.json` with audio and metadata stripped; no original files copied. Receipt links to original clip, normalized video, timestamps, preview, review log, and schedule. Store `receipt_sha256` in separate location; represented by environment variable `M2M_RECEIPT` in the example.

```bash
.venv/bin/python -m m2m intake private/numbers --recordings private/numbers-raw-dev --decisions private/review-dev.json
.venv/bin/python -m m2m intake private/numbers --recordings private/numbers-raw-dev --decisions private/review-dev.json --output private/numbers-intake
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-intake --expected "${M2M_RECEIPT:?}" --screen private/numbers-screen.html
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-intake --expected "${M2M_RECEIPT:?}" --recordings private/numbers-raw-dev --decisions private/review-dev.json
```

- Rerun consistency check for sealed materials without original clips. With original clips and review, re-encode and verify digests. Different FFmpeg or encoder versions may produce different byte outputs; verification retains original environment. External digests unavailable limit validation to internal consistency and cannot verify source or authorization.
- Recheck page must be outside acceptance directory; defaults to showing only development split. Review video for low motion, abnormal brightness, identical previews, frame differences, and long gaps. Time stamps come from actual frame display time. Auto hints are for review only and do not prove continuous viewing or automatically exclude materials. See [Public Seam Pressure Test](../reports/screen.md).
- Trigger a warning when the interval between adjacent frames reaches 250 milliseconds. Reject transcoding if the average frame rate is below 20 frames/second or if timestamps are not monotonically increasing. Perform frame-by-frame comparison between the source clip and the normalized video, allowing a time difference of 24 microseconds. Browser preview references [requestVideoFrameCallback](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback), while transcoding uses [FFmpeg's pass-through frame rate and timebase options](https://www.ffmpeg.org/ffmpeg.html). During verification, still inspect action completeness, naturalness, occlusion, subtitles, and scene transitions.

## 4. Distribute recordings, collect responses and review disagreements

After on-site verification, blind reading packages are created for corresponding segments. The same working directory and scheduling are always used, with independent saved summary receipts. `--audit-plan` Additionally, overlaps between recording and reading identifiers are investigated. This investigation relies on organizers consistently using identifiers across roles and cannot detect cases where the same individual switches to an alternate alias. The `private/numbers-incoming-01` in the command refers to the local directory containing a batch of new receipts.

```bash
.venv/bin/python -m m2m blind private/numbers-read --split dev --number-suite private/numbers-intake/suite/dev
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --init --desk
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --inbox private/numbers-incoming-01 --desk
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --desk --adjudicate
```

Bidding and receipt follow the procedures in Section 1. The command above demonstrates the unfrozen usage. To save the assignment summary, after completion of the assignment, replace `--init` in the initialization command with `--freeze` and execute it once; thereafter, each verification command shall include the `--assignment` and corresponding value of the study, always retaining the same set of `--audit-plan` and `--expected`. Each study and subset shall independently maintain its summary. The same applies to long messages.

**On development blind reading completion**, save the `panel_sha256` output independently and reference it as `M2M_DEV_PANEL`. This step is only valid if all acknowledgments, assignments, and eligibility checks pass. It binds to the actual page, sequence of each random item, assignment sheet, and original response, including the validation and assignment summary used at the time. Its purpose differs from the pre-assignment `assignment.sha256` and the on-verification `receipt_sha256`. It does not serve as evidence for post-hoc opinions, participant identities, or response processes.

New number has two expressers per route, assigned to different reader groups. Analysis splits by leading zero, repetition, adjacent repetition, digit count, substitution, and transposition. Check if both groups can correctly read the same number, and whether any errors are misread as the same value. Denominator vs. [trial decision](studies.md#decision-for-trial-mining) Consistent. Groups overlap, no horizontal summation.

**Check if the same person can read both sides correctly.** Workbench lists 0 to 3 pairs of correct readings per stream and recording. If each video has two correct votes but only one person reads both correctly, mark both clips for review. See [two scoring methods](studies.md) Still requires cross-reference with original video to determine source of ambiguity. Does not alter original per-question majority result.

**Check temporal differences.** After collection, verify the hit counts for each recording session in the first and second sequences. Only include segments where judgments are made in both the first and second sequence; list both as denominators. Readers can replay and navigate freely; the system does not know the actual viewing order. Differences are for review only.

**Review without altering scores.** `--adjudicate` After both assignment and acknowledgment are complete, generate a local `adjudicate.html`, listing questions with non-unanimous correct responses, existing annotations, or visual prompts. First, independently review the video clips, then compare the paired clips against the other side and recording version; display reference material if needed. The page does not include model answers, reader identifiers, or original annotations. Select possible causes and recommended actions, then click "record item" to export the feedback. Review can be performed in multiple sessions. Re-executing the same command and appending `--decisions private/downloaded-decisions.json` allows verification and restoration of feedback. The review feedback is linked to the current assignment, actual acknowledgment, issue list, and previously used verification summary. Original files downloaded are retained. Review feedback does not rewrite original questions, answers, or scores, and does not automatically delete any clips.

## 5. Decide when to test and record longer messages

Prioritize blind reading, indistinguishability, differences between two expressers, and error localization. If readers frequently confuse, verify materials and expression rules; create a new version, retain original failures. After development, decide whether to enable testing. Use original plan: test recorders must not appear in the development set. The following commands are for use only after testing is authorized.

```bash
.venv/bin/python -m m2m field-kit private/numbers private/numbers-test --split test
.venv/bin/python -m m2m intake private/numbers --include-test --dev-expected "${M2M_RECEIPT:?}" \
  --recordings private/numbers-raw-dev --decisions private/review-dev.json \
  --recordings private/numbers-raw-test --decisions private/review-test.json \
  --output private/numbers-full
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-full \
  --expected "${M2M_FULL_RECEIPT:?}" --dev-expected "${M2M_RECEIPT:?}" \
  --screen private/numbers-test-screen.html --split test
```

Uses new external summary. `--dev-expected` also provides the original development package's receipt summary, which is used to reconstruct the old receipt using only development entries during merge and reconciliation. It verifies original clips, normalized videos, speaker IDs, review fields, scheduling, and frame checks, ignoring cross-set preview matches introduced due to test set additions. If inconsistent, retains the original and investigates authorization changes, retakes, or encoding environment differences. Without this option, only checks the current package.

Replace blind reading with a new directory. Retain the original development acknowledgment and development package for item-by-item verification. Testing will not reuse development personnel, nor will versions be selected based on test scores. Personnel assignments for both stages should be verified prior to recording. The following optional cross-checking applies to studies that have undergone `--audit-plan` verification of blind reading and retained completion summaries.

```bash
.venv/bin/python -m m2m blind private/numbers-test-read --split test --number-suite private/numbers-full/suite/test
.venv/bin/python -m m2m panel private/numbers-test-read \
  --number-suite private/numbers-full/suite/test --audit-plan private/numbers \
  --expected "${M2M_FULL_RECEIPT:?}" --dev-panel private/numbers-read "${M2M_DEV_PANEL:?}" --init --desk
```

Thereafter, verification, freezing, and receipt all retain the same set of `--dev-panel` parameters, with `--init` applied only on the first use. The system reconstructs the development acknowledgment from the merged package and rechecks the development page, responsibilities, and answer sheets. When a development reader appears in the recording log, the full cross-checking process is halted. When a test reading package uses the same development reader, a conflict is flagged and the corresponding receipt is blocked. If the test assignment is frozen during cross-checking, even omitting the cross-check parameters will still fail. Reader identifiers are not written to pages or results. When cross-checking is disabled, `--audit-plan` still verifies the current reader and recorder, but does not retrieve the blind-reading records from the subsequent stage. Readers with different identifiers but representing the same individual still require recognition by the organizer.

[Personnel Assignment and Semantic Rules](collection.md) Independent. Use `plan` to create a long message plan, or reuse an existing one. Store original clips, review, approval, and blind reading files separately.

```bash
.venv/bin/python -m m2m plan private/messages
.venv/bin/python -m m2m field-kit private/messages private/messages-dev --split dev
.venv/bin/python -m m2m intake private/messages --recordings private/messages-raw-dev --decisions private/messages-review-dev.json --output private/messages-intake
.venv/bin/python -m m2m verify-intake private/messages private/messages-intake --expected "${M2M_MESSAGE_RECEIPT:?}" --screen private/messages-screen.html
.venv/bin/python -m m2m blind private/messages-read --split dev --message-suite private/messages-intake/suite/dev
.venv/bin/python -m m2m panel private/messages-read --message-suite private/messages-intake/suite/dev --audit-plan private/messages --expected "${M2M_MESSAGE_RECEIPT:?}" --init --desk
```

Long message readers must provide a complete sentence, key points, and clear affirmative or negative responses, supplemented by additional observed facts, or full rejection. A majority is formed only when at least two submissions agree on normalized facts. Field-by-field voting may reconstruct sentences never previously answered, so diagnosis relies only on correct target field reading. Transcription comparison is limited to Mandarin lip movements and handwriting. Natural sign language allows variable word order and is not scored for word-by-word accuracy. When using a custom corpus, all steps receive the same `--pairs`.

## Rehearse the workflow

```bash
.venv/bin/python -m unittest tests.test_field tests.test_panel tests.test_screen tests.test_pilot tests.test_message_reading tests.test_reading_order -v
.venv/bin/python -m tests.rehearse
.venv/bin/python -m tests.rehearse --balanced --space-pairs
```

Last two: demonstrate default setup and combined new options. Each iteration traverses 684 acquisition positions with temporary color cards, generating and validating 2,052 simulated judgments. Re-decoding performed multiple times, time-consuming. Script does not accept research paths; temporary outputs are deleted upon test completion. Browser acceptance see [Interface Guide](webui.md#optional-offline-browser-acceptance) Mechanical rehearsal cannot verify human understanding of instructions, naturalness of sign language, authenticity of authorization, or a model's ability to perform novel tasks.
