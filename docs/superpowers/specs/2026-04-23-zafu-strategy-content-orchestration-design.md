# ZAFU Strategy Content Orchestration Design

Date: 2026-04-23
Status: Implementation-ready

## Scope

This work organizes the local source PDFs under `doc/源材料` into the `/strategy/zafu` campus guide module. All factual content must come only from those local source files. External sources, inferred facts, and unverifiable additions are out of scope.

The module follows the local navigation and content rules in:

- `doc/网站导航框架.json`
- `doc/内容模型与录入规范.md`
- `doc/Agent内容整理工作单位.md`

New-student-only content, including freshman registration and military training, is excluded from the current `/strategy/zafu` main structure. Long-term reusable facts from those PDFs, such as app usage, dormitory, transport, logistics services, and general campus navigation, may be extracted into the relevant general topic page only when the source page itself supports a non-new-student use case. Excluded new-student-only content must still be recorded as covered or excluded so source coverage remains auditable.

## Chosen Approach

Use approach B: parallel extraction with main-agent consolidation and single-writer finalization.

The main agent owns the final output and makes all final decisions. Subagents produce structured intermediate artifacts only. They do not directly edit the final `src/content/strategy/zafu/**/index.md` files, which prevents overwrite conflicts and formatting drift.

Within that overall approach, Stage 2 uses a hybrid text pipeline: native PDF text extraction first, then selective pre-OCR on suspicious pages before formal fact extraction begins. OCR is an internal deterministic preprocessing step, not a separate operator stage, and it writes auditable intermediate artifacts under `.tmp-analysis/zafu-content-orchestration/`.

Rejected alternatives:

- Serial main-agent-only processing is simpler but too slow and context-heavy for about 40 PDFs and hundreds of pages.
- Full-page OCR across every page is simpler to reason about operationally but too expensive and too noisy for already text-extractable PDFs.
- Highly automated batch OCR/LLM processing is faster but riskier for source boundaries, page placement, image quality, and fact traceability.

## Deliverables

### Final content tree

The target structure is rooted at `src/content/strategy/zafu`.

Required base pages:

- Module homepage: `index.md`
- Five primary section homepages: `campus-guide`, `daily-life`, `service-hall`, `study-growth`, `digital-campus`
- Twenty-one primary topic pages from `doc/网站导航框架.json`
- Secondary entry homepage: `topics/index.md`
- Four secondary topic pages: `term-notices`, `holiday-stay`, `graduation-leaving`, `campus-notices`

This is a total of 32 base Markdown files: `1 + 5 + 21 + 1 + 4`.

The topic page is the main writing unit. Each `topic/index.md` must contain 4 to 8 second-level headings for page anchors. Section homepages only provide overview and routing. They must not duplicate detailed topic content.

Assets are stored inside the corresponding topic directory under `assets/`. A `details/` page is created only when content is long, independently understandable, and time-sensitive enough to justify a separate child page.

### Repo-tracked audit package

The workflow must also produce a committed audit package under `docs/superpowers/reports/zafu-content/`:

- `source-index.json`
- `duplicate-groups.json`
- `source-coverage.json`
- `page-sources.json`
- `image-manifest.json`

These files are the final audit surface for source coverage, deduplication, subsection traceability, and image provenance.

### Transient working directory

All intermediate machine-generated artifacts live under `.tmp-analysis/zafu-content-orchestration/`. This directory is for extraction, cleaning, validation, drafts, and staged image crops. It is not the final content output.

## Write Scope and Agent Roles

### Main agent

The main agent is the only writer for:

- `src/content/strategy/zafu/**/index.md`
- `src/content/strategy/zafu/**/details/**`
- `src/content/strategy/zafu/**/assets/**`
- `docs/superpowers/reports/zafu-content/**`

Responsibilities:

- Create the 32-file base skeleton before substantive writing begins.
- Build the full PDF index, including page count, hash, duplicate groups, likely topic candidates, text status, and image-heavy pages.
- Define and enforce the intermediate artifact contracts in this document.
- Assign independent work to subagents by PDF batch, topic group, image batch, or validation batch.
- Fold exact duplicate PDFs into a canonical source while retaining duplicate evidence.
- Decide final placement for reusable facts versus excluded new-student-only material.
- Resolve conflicts using evidence from validation subagents.
- Approve images before they enter final `assets/`.
- Create final files and audit package outputs.
- Run the final quality gate before reporting completion.

### Information extraction subagents

Each extraction subagent receives a bounded PDF batch or topic group after source indexing is complete. It writes only JSON or JSONL artifacts under `.tmp-analysis/zafu-content-orchestration/extractions/`.

It must not edit final Markdown, final audit files, or final assets.

### Image decision subagents

Image subagents inspect pages that contain maps, screenshots, process diagrams, window photos, or visually dense layouts. They write only JSON or JSONL decision files under `.tmp-analysis/zafu-content-orchestration/image-decisions/` and may stage crops under `.tmp-analysis/zafu-content-orchestration/crops/`.

They do not copy files into final `assets/`.

### Cross-validation subagents

Validation subagents compare records that have already been extracted. They write only JSON or JSONL artifacts under `.tmp-analysis/zafu-content-orchestration/validations/`.

They validate facts, not whole pages.

### Draft assembly subagents

Summary subagents generate draft `topic/index.md` content from extracted and validated records. They write only under `.tmp-analysis/zafu-content-orchestration/drafts/`.

Each draft bundle includes:

- A Markdown draft file
- A sidecar source map file that maps headings or blocks to extracted record IDs

They do not write final files.

## Working Directories and File Contracts

The transient workspace uses this structure:

```text
.tmp-analysis/zafu-content-orchestration/
  source-index.json
  duplicate-groups.json
  page-text/
  ocr/
  ocr-renders/
  extractions/
  validations/
  image-decisions/
  crops/
  drafts/
```

Rules:

- No subagent writes outside its assigned file inside this tree.
- No artifact is append-only across multiple subagents. Each batch gets its own output file.
- Final audit files are derived from this transient tree and written once by the main agent.
- Exact duplicate PDFs are indexed but not dispatched for duplicate extraction work.
- `page-text/` remains the only text input consumed by downstream extraction workers.
- `ocr/` is an audit-only workspace for per-page OCR attempts, decisions, and failures.
- `ocr-renders/` stores only the rendered page images that were actually sent to OCR.

## Execution Stages

### Stage 0: Skeleton lock-in

Before substantive writing, create the 32 base Markdown files described in `doc/Agent内容整理工作单位.md`.

Purpose:

- Lock the final write scope early
- Make missing-page verification trivial
- Keep section homepages and topic pages distinct from the start

At this stage the files may be stubs, but route ownership must be fixed.

### Stage 1: Source intake and deduplication

Scan every PDF under `doc/源材料` and build `source-index.json` plus `duplicate-groups.json`.

Required fields per source index record:

- `source_id`
- `file_name`
- `relative_path`
- `sha256`
- `page_count`
- `duplicate_status`: `canonical|exact_duplicate|variant_candidate`
- `canonical_source_id`
- `likely_topics`
- `contains_new_student_only_content`
- `image_heavy_pages`
- `text_status_summary`

`text_status_summary` may be initialized as `pending` in Stage 1 and must be finalized after Stage 2 page-text classification completes.

Deduplication rules:

- Exact hash duplicates are folded immediately into a canonical source group.
- Same-title files with different hash or page count remain separate as `variant_candidate` until validation resolves them.
- Exact duplicates remain in the audit package but are skipped during further extraction dispatch.

### Stage 2: Page text cleaning and visual classification

For each canonical or variant source, extract per-page text and save cleaned page records under `.tmp-analysis/zafu-content-orchestration/page-text/`.

Stage 2 is the last preprocessing step before formal extraction. It must automatically attempt OCR on suspicious pages during `extract-page-text` rather than relying on a separate manual prepass.

Required fields per page-text record:

- `source_id`
- `source_file`
- `page_number`
- `raw_char_count`
- `cleaned_char_count`
- `native_cleaned_char_count`
- `ocr_cleaned_char_count`
- `text_status`: `clean_text|noisy_text|ocr_required|image_only|discarded_visual`
- `cleaned_text`
- `removed_patterns`
- `needs_image_review`
- `needs_ocr`
- `likely_visual_type`
- `text_source`: `native|ocr|merged|empty`
- `ocr_attempted`
- `ocr_status`: `not_needed|used|fallback_native|failed|skipped_unconfigured`
- `ocr_audit_rel_path`

Cleaning rules:

- Remove recurring watermark and ad noise such as `wechat2pdf`, `print-online`, coupon links, duplicated footer text, and obvious export garbage.
- Preserve page numbers, labels, table content, button names, and office names.
- Mark each page as one of `clean_text`, `noisy_text`, `ocr_required`, `image_only`, or `discarded_visual`.

Selective OCR trigger rules:

- `extract-page-text` must first run native PDF text extraction and initial cleaning for every page.
- OCR is attempted automatically when any one of these conditions is true:
  - cleaned text is empty
  - cleaned text has fewer than 80 non-whitespace characters
  - initial classification marks the page as `ocr_required` or `image_only`
  - text quality collapses after noise removal, suggesting watermarks or export junk dominate the extracted text
- OCR is not attempted on clearly decorative or irrelevant pages when deterministic heuristics can confidently classify them as non-informational visuals.
- A page with fewer than 80 non-whitespace characters after all processing and clear visual density should still be flagged for image review.

Text selection rules:

- Native text remains the default when it is already usable and OCR does not provide a meaningful improvement.
- OCR text is selected when it is deterministically better by coverage and character quality.
- A merged result is allowed only when deterministic de-duplication can combine complementary native and OCR fragments without inventing text.
- `cleaned_text` always stores the final selected text seen by downstream extraction workers.
- `text_status` reflects the post-OCR result, not the pre-OCR suspicion state. A page may start as `ocr_required` and end as `clean_text` after OCR succeeds.
- `ocr_required` and `image_only` therefore mean "OCR attempted or intentionally skipped and still insufficient for reliable extraction", not merely "OCR pending."

OCR audit artifacts:

- Every source processed in Stage 2 must emit a matching audit file under `.tmp-analysis/zafu-content-orchestration/ocr/{source_id}.jsonl`.
- Pages that triggered OCR must render a deterministic PNG under `.tmp-analysis/zafu-content-orchestration/ocr-renders/{source_id}-p{page}.png`.
- Pages that did not trigger OCR still receive a concise audit row explaining why OCR was not needed.

Required fields per OCR audit record:

- `source_id`
- `source_file`
- `page_number`
- `trigger_reasons`
- `render_rel_path`
- `native_raw_text`
- `native_cleaned_text`
- `ocr_raw_text`
- `ocr_cleaned_text`
- `selected_text_source`
- `selected_text`
- `model`
- `base_url`
- `interface`: `chat.completions`
- `status`: `not_needed|used|fallback_native|failed|skipped_unconfigured`
- `error_message`

OpenAI-compatible OCR execution rules:

- OCR is performed through an OpenAI-compatible SDK client configured by `OPENAI_API_KEY`, `OPENAI_BASE_URL`, and `OPENAI_MODEL`.
- The implementation must use the compatibility-oriented chat completions interface rather than relying on provider-specific responses APIs.
- The OCR prompt must request plain transcription only. It must not summarize, normalize, or infer missing text.
- Missing OCR configuration does not fail the batch. The page falls back to native extraction, and the audit row uses `skipped_unconfigured`.
- OCR failures do not fail the batch. The page falls back to native extraction when possible, and the audit row records the failure.
- OCR audit artifacts must never record `OPENAI_API_KEY`.

### Stage 3: Fact extraction

Extraction subagents read source index records plus cleaned page text and emit record files under `.tmp-analysis/zafu-content-orchestration/extractions/`.

Each extraction record must already be classified against the local content model. `Candidate topic` alone is not sufficient.

Required fields per extraction record:

- `record_id`
- `source_id`
- `source_file`
- `page_start`
- `page_end`
- `section_slug`
- `topic_slug`
- `content_type`
- `timeliness`
- `audience`
- `campus`
- `stage`
- `block_type`
- `block_title`
- `fact_kind`
- `fact_text`
- `supporting_evidence`
- `contacts`
- `entry_links`
- `new_student_reuse`: `general_reusable|new_student_only|needs_review`
- `suggested_output`: `topic_index|topic_details|secondary_topic_index|secondary_topic_detail|exclude`
- `needs_validation`
- `validation_reason`
- `confidence`
- `main_agent_notes`

An extraction record is invalid if it omits `section_slug`, `topic_slug`, `content_type`, or the source page span.

### Stage 4: Targeted cross-validation

Validation is mandatory only for facts that actually carry risk. It is not required for every overlapping sentence.

Mandatory validation categories:

- Dates, deadlines, holiday windows, and application windows
- Office locations, service windows, contact numbers, and named departments
- System entry paths, button labels, and login routes
- Fees, percentages, quotas, subsidy amounts, and eligibility conditions
- Facts promoted from new-student materials into the general module
- Facts reused across multiple final pages
- Facts with conflicting wording or conflicting numbers across sources

Detection rule for multi-page reuse:

- Multi-page reuse is detected after initial draft assembly by scanning `drafts/*.sources.json` for any `record_id` that fans out to more than one final page path or heading.
- Any reused record that is not already validated must be sent through a validation backfill pass before Stage 6 final write.

Facts that do not require mandatory validation:

- Single-source stable overviews that are clearly descriptive rather than procedural
- Topic introductions and routing summaries
- Stable facility descriptions with no dates, numbers, or procedural promises

Each validation record must include:

- `validation_id`
- `record_ids`
- `issue_type`: `duplicate|conflict|timeliness|contact|path|numeric|reuse_from_new_student`
- `fact_under_review`
- `decision`: `keep|merge|discard|needs_main_agent_review`
- `winning_source_ids`
- `resolution_text`
- `confidence`

If a required validation cannot resolve a conflict, the fact is omitted from the final text or reduced to a generic statement that does not assert the disputed detail.

### Stage 5: Draft assembly

Draft subagents consume extracted records plus validation results and write draft bundles under `.tmp-analysis/zafu-content-orchestration/drafts/`.

Each topic draft bundle must contain:

- `drafts/{section_slug}__{topic_slug}.md`
- `drafts/{section_slug}__{topic_slug}.sources.json`

Minimum required fields for `drafts/{section_slug}__{topic_slug}.sources.json`:

- `page_path`
- `heading`
- `block_type`
- `record_ids`
- `source_ids`
- `page_spans`
- `validation_ids`

Each draft must already follow the local content model and template choice:

- `guide`
- `service`
- `process`
- `faq`
- `tool`
- `map`
- `topic`
- `notice`

Required metadata for each draft page:

- `id`
- `title`
- `slug`
- `section_slug`
- `topic_slug`
- `content_type`
- `nav_l1`
- `nav_l2`
- `nav_l3`
- `timeliness`
- `status`
- `audience`
- `campus`
- `stage`
- `summary`
- `keywords`
- `source_docs`
- `cross_verified_by`
- `last_verified_at`

Plus any type-specific required fields from the validation matrix below.

Draft metadata derivation rules:

- `status` is always `draft` inside `.tmp-analysis/zafu-content-orchestration/drafts/`.
- `id`, `slug`, `nav_l1`, `nav_l2`, `nav_l3`, and `keywords` must be explicit in the draft bundle. They must not be left for implicit derivation during final write.

Template validation matrix:

- `guide`
  Required blocks: `intro`, `table`, `faq`
  Optional blocks: `warning`
  Optional fields: `entry_links`
- `service`
  Required blocks: `intro`, `checklist`, `steps`, `table`, `faq`
  Required fields: `contacts`, `entry_links`, `last_verified_at`
- `process`
  Required blocks: `intro`, `checklist`, `steps`, `warning`, `faq`
  Required fields: `timeliness`, `effective_start`, `effective_end`
- `topic`
  Required blocks: `intro`, `table`, `warning`, `faq`
  Recommended child types: `guide`, `service`, `notice`, `tool`
- `notice`
  Required blocks: `table`, `warning`
  Required fields: `effective_start`, `effective_end`, `last_verified_at`
- `map`
  Project-specific rule: treat as a `guide` page specialized for spatial navigation
  Required blocks: `intro`, `table`, `faq`
  Optional blocks: `warning`
- `tool`
  Project-specific rule: concise entry page for systems or utility access
  Required blocks: `intro`, `table`
  Required fields: `entry_links`
  Optional blocks: `steps`, `faq`, `warning`
- `faq`
  Project-specific rule: question-driven aggregation page
  Required blocks: `intro`, `faq`
  Optional blocks: `table`, `warning`

Draft body rules:

- Every `topic/index.md` draft has 4 to 8 `##` headings.
- Section homepages remain overview and routing only.
- A `notice` or strongly time-bounded flow may be proposed as a `details/` child page only when the content is long, independent, and not suitable as a short subsection inside the parent page.

### Stage 6: Final write

The main agent alone writes final Markdown, chooses whether to materialize `details/`, and copies approved images into final `assets/`.

Final page rules:

- Stable knowledge belongs in primary topic pages.
- Term, annual, temporary, or dated content belongs in `topics` or a `details/` page.
- A dated notice may contribute a stable summary to a primary topic page only when the stable rule is explicit in the source and either cross-validated or clearly evergreen.
- New-student-only facts remain excluded unless the extraction record is marked `general_reusable` or the main agent resolves a `needs_review` decision in favor of reuse.

### Stage 7: Verification and audit export

After final write, the main agent derives and commits the audit package under `docs/superpowers/reports/zafu-content/`.

The required final audit files are:

- `source-index.json`: all source-level metadata after canonicalization
- `duplicate-groups.json`: canonical source plus exact duplicates and variant candidates
- `source-coverage.json`: one record per original PDF with status such as `covered`, `partially_reused`, `excluded`, `exact_duplicate`, `variant_pending`, or `variant_superseded`
- `page-sources.json`: mapping from final page and subsection heading to `record_id` and source pages
- `image-manifest.json`: provenance and mount point for every kept image

Minimum required fields for `duplicate-groups.json`:

- `group_id`
- `canonical_source_id`
- `exact_duplicate_source_ids`
- `variant_candidate_source_ids`
- `resolution_status`: `exact_only|variant_pending|variant_resolved`
- `resolution_notes`

Minimum required fields for `source-coverage.json`:

- `source_id`
- `file_name`
- `coverage_status`: `covered|partially_reused|excluded|exact_duplicate|variant_pending|variant_superseded`
- `canonical_source_id`
- `used_in_pages`
- `reason`

Minimum required fields for `page-sources.json`:

- `page_path`
- `section_slug`
- `topic_slug`
- `heading`
- `record_ids`
- `source_ids`
- `page_spans`
- `validation_ids`

Minimum required fields for `image-manifest.json`:

- `image_id`
- `source_id`
- `source_file`
- `page_number`
- `crop_box`
- `decision_reason`
- `target_page_path`
- `target_heading`
- `final_rel_path`
- `confidence`

## Content Placement Rules

Placement decisions follow these rules:

- Stable campus knowledge goes to the 21 primary topic pages.
- Recurring time-bounded clusters go to the four secondary topics under `topics/`.
- Individual dated notices or batch-specific flows go to `details/` only when they are long enough and independent enough to deserve their own page.
- Section homepages and the module homepage summarize and route. They do not absorb detailed operational content.
- Large mixed PDFs must be split by reusable subject, not copied as one page.

Examples:

- A logistics handbook can feed `logistics-hall`, `campus-card`, `repair`, `utilities`, and `holiday-stay`.
- A graduation guide can feed `graduation-leaving` plus stable dormitory clean-out guidance only if the stable portion is clearly separable from the dated batch notice.
- A new-student FAQ can feed general FAQ or routing text only when the extracted fact is still valid for non-new students and is treated as reusable rather than freshman-specific.

## Image Rules

Images are kept only when they directly support a specific subsection and cannot be communicated as clearly by text alone.

Keep candidates:

- Campus maps
- Building or service-window location diagrams
- Process diagrams
- Screenshots that clarify a navigation path in app or system flows

Discard candidates:

- Decorative photos
- Advertisements and coupon banners
- Repeated screenshots
- Pages that only restate text already captured cleanly
- Screenshots whose usefulness depends on a dated banner, temporary button, or year-specific notice

Image file rules:

- Stage crops first under `.tmp-analysis/zafu-content-orchestration/crops/`
- Final filenames use deterministic names such as `{topic_slug}-{source_id}-p{page}-{label}.png`
- Final path is `src/content/strategy/zafu/{section_slug}/{topic_slug}/assets/`
- Every kept image must have a source page and mounted heading recorded in `image-manifest.json`

Required fields per `image-decisions/*.jsonl` record:

- `image_id`
- `source_id`
- `source_file`
- `page_number`
- `visual_type`
- `decision`: `keep|discard|needs_main_agent_review`
- `decision_reason`
- `crop_box`
- `target_section_slug`
- `target_topic_slug`
- `target_heading`
- `staging_path`
- `confidence`

## Quality Gates

Before completion:

- All 32 base Markdown files exist.
- Every source PDF is represented in `source-coverage.json`.
- Exact duplicate groups identify canonical source and duplicate filenames.
- Variant candidates remain distinct until explicitly resolved, and any unresolved case is labeled `variant_pending` in `source-coverage.json`.
- Every final topic page has 4 to 8 `##` headings.
- Section pages remain overview and routing pages.
- Final metadata fields match the local content model for the selected page type.
- Every final subsection in `page-sources.json` maps to at least one extracted source record.
- Every mandatory-validation fact has a corresponding validation record.
- Images referenced in Markdown exist on disk.
- Every kept image maps to one specific subsection and one source page.
- Every processed source has both `page-text/{source_id}.jsonl` and `ocr/{source_id}.jsonl`.
- Every page with `ocr_attempted=true` has a matching OCR audit row.
- Every page with OCR status `used` or `failed` records the model, base URL, and final text-source decision.
- No external material appears in final text.
- No unsupported expansion or invented contact, time, location, URL, or policy appears.
- No final page contains unresolved placeholders such as `TODO`, `TBD`, or missing source markers.

## Initial Source Findings

The initial local scan found 40 PDF files under `doc/源材料`. Sampled PDFs were text-extractable through `pypdf` on the first three pages, but raw extraction is noisy because many files contain watermarks, export banners, coupon fragments, screenshots, and image-heavy layouts. That is why Stage 2 now uses a hybrid path: native extraction and cleaning for every page, followed by selective OCR on suspicious pages before formal extraction begins.

Exact duplicate groups found by content hash:

- `【新生成长手册】请查收你的宿舍攻略！东湖、衣锦校区大合集 (1).pdf` and `【新生成长手册】请查收你的宿舍攻略！东湖、衣锦校区大合集.pdf`
- `初见·新程___2025级新生军训全攻略！这些细节别错过～ (1).pdf` and `初见·新程___2025级新生军训全攻略！这些细节别错过～.pdf`
- `初见·新程___衣食住行一篇搞定，萌新请速速收藏！ (1).pdf` and `初见·新程___衣食住行一篇搞定，萌新请速速收藏！.pdf`
- `初见•新程｜新生必看！智慧浙农林App全攻略，一键解锁校园便捷生活 (1).pdf` and `初见•新程｜新生必看！智慧浙农林App全攻略，一键解锁校园便捷生活.pdf`
- `最全攻略，一键收藏！浙江农林大学师生寒假留校指南 (1).pdf` and `最全攻略，一键收藏！浙江农林大学师生寒假留校指南 (2).pdf`

One similarly titled 寒假留校 PDF has a different hash and page count, so it must be treated as a `variant_candidate` source until validation decides whether it is an older, shorter, or transformed version.

## Implementation Handoff

After this design is approved, the next step is to create a concrete implementation plan. The plan must cover:

- Skeleton file creation
- PDF hashing and indexing
- Page-text extraction and cleanup
- Default automatic selective OCR during `extract-page-text`
- OCR audit artifact generation under `ocr/` and `ocr-renders/`
- OpenAI-compatible SDK configuration and failure handling
- Extraction and validation artifact generation
- Draft bundle generation
- Final Markdown and asset writing
- Audit package export
- Verification commands for quality gates
