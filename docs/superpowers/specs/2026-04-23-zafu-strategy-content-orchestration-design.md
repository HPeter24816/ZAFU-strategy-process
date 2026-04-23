# ZAFU Strategy Content Orchestration Design

Date: 2026-04-23

## Scope

This work organizes the local source PDFs under `doc/源材料` into the `/strategy/zafu` campus guide module. All factual content must come only from those local source files. External sources, inferred facts, and unverifiable additions are out of scope.

The module follows the local navigation and content rules in:

- `doc/网站导航框架.json`
- `doc/内容模型与录入规范.md`
- `doc/Agent内容整理工作单位.md`

New-student-only content, including freshman registration and military training, is excluded from the current `/strategy/zafu` main structure. Long-term reusable facts from those PDFs, such as app usage, dormitory, transport, and logistics services, may be extracted into the relevant general topic page when the source page supports it. Excluded new-student-only content must still be recorded as covered or excluded so source coverage remains auditable.

## Chosen Approach

Use approach B: parallel extraction with main-agent consolidation and single-writer finalization.

The main agent owns the final output and makes all final decisions. Subagents produce structured intermediate results only. They do not directly edit the final `src/content/strategy/zafu/**/index.md` files, which prevents overwrite conflicts and formatting drift.

Rejected alternatives:

- Serial main-agent-only processing is simpler but too slow and context-heavy for about 40 PDFs and hundreds of pages.
- Highly automated batch OCR/LLM processing is faster but riskier for source boundaries, image relevance, and conflict handling.

## Output Structure

The target structure is rooted at `src/content/strategy/zafu`.

Required pages:

- Module homepage: `index.md`
- Five primary section homepages: `campus-guide`, `daily-life`, `service-hall`, `study-growth`, `digital-campus`
- Twenty-one primary topic pages from `doc/网站导航框架.json`
- Secondary entry homepage: `topics/index.md`
- Four secondary topic pages: `term-notices`, `holiday-stay`, `graduation-leaving`, `campus-notices`

The topic page is the main writing unit. Each `topic/index.md` must contain 4 to 8 second-level headings for page anchors. Section homepages only provide overview and routing. They must not duplicate detailed topic content.

Assets are stored inside the corresponding topic directory under `assets/`. A `details/` page is created only when content is long, independent, and time-sensitive enough to justify a separate page.

## Agent Roles

### Main Agent

Responsibilities:

- Build the full PDF index, including page count, duplicate groups, likely topic, and image-heavy pages.
- Define and enforce the extraction schema.
- Assign independent work to subagents by PDF batch, topic, image batch, or validation batch.
- Fold exact duplicate PDFs into a canonical source while retaining duplicate evidence.
- Decide final placement for reusable facts versus excluded new-student-only material.
- Resolve conflicts using evidence from validation subagents.
- Create final files, assets, and coverage records.
- Run the final quality gate before reporting completion.

### Information Extraction Subagents

Each extraction subagent receives a bounded PDF batch or topic group. It returns structured facts and does not edit final files.

Required output fields:

- Source file name
- Page number or page range
- Candidate topic
- Extracted result
- Tables, flows, time conditions, target audience, locations, contacts, entry paths, warnings, FAQ
- Conflict points or weak evidence
- Confidence
- Suggested landing location: `topic`, `assets`, or `details`
- Items requiring main-agent decision

### Image Decision Subagents

Image subagents inspect pages that contain maps, screenshots, process diagrams, window photos, or visually dense layouts.

Required output fields:

- Source file name
- Page number or screenshot page
- Visual type
- Reason to keep or discard
- Suggested crop region
- Suggested filename
- Suggested save path
- Suggested mounted section
- Confidence
- Items requiring main-agent decision

Images are kept only when they directly support a specific page subsection. Decorative images, advertisements, redundant photos, and unsupported visuals are discarded.

### Cross-Validation Subagents

Validation subagents compare same-topic facts across multiple sources.

Required output fields:

- Compared sources and pages
- Fact under review
- Duplicate, conflict, timeliness, or wording issue
- Evidence chain
- Suggested action: keep, merge, discard, or require review
- Confidence
- Main-agent decision needed

Overlapping facts require at least one validation pass before they become final text.

### Final Summary Subagents

Summary subagents generate draft `topic/index.md` content, asset manifests, and `details/` candidates from already extracted and validated evidence.

They must preserve source references in notes or comments for main-agent review. They do not write final files.

## Content Rules

Facts must be source-backed and traceable to a PDF file and page. If a claim cannot be traced, it is omitted.

Stable knowledge belongs in primary topic pages. Term, annual, temporary, or dated content belongs in `topics` or a `details/` page. Current-module pages should avoid turning a dated notice into a permanent fact unless the stable part is separately supported.

Topic pages should use clear guide-style prose, concise tables where useful, and FAQ only when the source material contains question-answer-style content or repeated practical concerns.

New-student-only facts are excluded from final `/strategy/zafu` pages unless they also serve a general, non-new-student use case.

## Quality Gates

Before final completion:

- Every source PDF must be represented in a coverage record as covered, duplicate, partially reused, or excluded.
- Exact duplicate groups must identify the canonical source and duplicate filenames.
- Each final topic page must have 4 to 8 `##` headings.
- Section pages must remain overview and routing pages.
- All final facts must trace to local source PDFs and page numbers.
- Overlapping facts must have at least one cross-validation pass.
- Images referenced in Markdown must exist on disk.
- Each kept image must map to a specific subsection and have a source page.
- No external material may appear in final text.
- No unsupported expansion or invented contact, time, location, URL, or policy may appear.

## Initial Source Findings

The initial local scan found 40 PDF files under `doc/源材料`. All sampled PDFs were text-extractable through `pypdf` on the first three pages.

Exact duplicate groups found by content hash:

- `【新生成长手册】请查收你的宿舍攻略！东湖、衣锦校区大合集 (1).pdf` and `【新生成长手册】请查收你的宿舍攻略！东湖、衣锦校区大合集.pdf`
- `初见·新程___2025级新生军训全攻略！这些细节别错过～ (1).pdf` and `初见·新程___2025级新生军训全攻略！这些细节别错过～.pdf`
- `初见·新程___衣食住行一篇搞定，萌新请速速收藏！ (1).pdf` and `初见·新程___衣食住行一篇搞定，萌新请速速收藏！.pdf`
- `初见•新程｜新生必看！智慧浙农林App全攻略，一键解锁校园便捷生活 (1).pdf` and `初见•新程｜新生必看！智慧浙农林App全攻略，一键解锁校园便捷生活.pdf`
- `最全攻略，一键收藏！浙江农林大学师生寒假留校指南 (1).pdf` and `最全攻略，一键收藏！浙江农林大学师生寒假留校指南 (2).pdf`

One similarly titled寒假留校 PDF has a different hash and page count, so it must be treated as a distinct source until validation decides whether it is an older, shorter, or transformed version.

## Implementation Handoff

After this design is approved, the next step is to create a concrete implementation plan. The plan should cover PDF text extraction, image inspection and export, structured intermediate artifacts, subagent task batches, final Markdown generation, and verification commands.
