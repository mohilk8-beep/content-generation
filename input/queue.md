# Content generation queue

- Add one topic Markdown filename per row.
- Each topic file must live directly in `input/topics/` and contain `## Topic`
  and `## Context` sections.
- Keep exactly one topic in `generate` status during normal processing. Later
  topics should be `queued`.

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

| Filename | Status | Last run (IST) | Initial draft words | Final draft words | Initial draft tokens | Final draft tokens | AI provider | AI model | Run notes |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| test-topic.md | generate |  |  |  |  |  |  |  |  |
| test-topic-2.md | queued |  |  |  |  |  |  |  |  |
