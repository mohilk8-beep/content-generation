# Content generation queue

- Add one topic Markdown filename per row.
- Each topic file must live directly in `input/topics/` and contain `## Topic`
  and `## Context` sections.
- Keep exactly one topic in `generate` status during normal processing. Later
  topics should be `queued`.
- At run start, the script records the date, AI provider, and model. After the
  first AI call succeeds, it immediately records the initial draft's word and
  approximate token counts. After the second AI call succeeds, it immediately
  records the final draft's word and approximate token counts.

## Status taxonomy

- `queued` - Waiting for its turn to be generated.
- `generate` - Selected for the next run. Normally, only one topic should
  have this status.
- `completed` - Both generation steps succeeded.
- `failed` - A generation step failed.

## Failed status and retry

When generation fails, the script marks the topic `failed`, records the error
in `Run notes`, and does not promote the next queued topic. To retry, change
the failed topic's status to `generate` and run the script again. If refinement
fails after the initial draft was created, that draft remains saved.

| Filename | Status | Last run date | Initial draft words | Final draft words | Initial draft tokens | Final draft tokens | AI provider | AI model | Run notes |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| 01_channel_aware_pricing.md | completed | 2026-11-28 | 1480 | 1159 | 2072 | 1623 | openai | gpt-4.1-mini |  |
| 02_multichannel_catalog.md | generate |  |  |  |  |  |  |  |  |
| 03_shared_inventory_and_overselling.md | queued |  |  |  |  |  |  |  |  |
| 04_unified_omnichannel_platform.md | queued |  |  |  |  |  |  |  |  |
