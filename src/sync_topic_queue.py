"""Add topic Markdown files missing from input/queue.md."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]  # Project root directory.
TOPIC_DIR = ROOT / "input" / "topics"  # Topic Markdown directory.
QUEUE_FILE = ROOT / "input" / "queue.md"  # Markdown queue file.

#Append missing topic rows; return the filenames added.
def sync_queue() -> list[str]:

    queue_text = QUEUE_FILE.read_text(encoding="utf-8")  # Existing queue contents.
    lines = queue_text.splitlines(keepends=True)  # Queue lines with newline endings.

    header_index = next(
        (
            index
            for index, line in enumerate(lines)
            if "filename" in line.casefold() and "status" in line.casefold() and line.strip().startswith("|")
        ),
        None,
    )
    if header_index is None:
        raise ValueError("queue.md must have a Markdown table with Filename and Status columns")

    headers = [cell.strip().casefold() for cell in lines[header_index].strip().strip("|").split("|")]
    if "filename" not in headers or "status" not in headers:
        raise ValueError("queue.md table must have Filename and Status columns")

    existing_names: set[str] = set()  # Topic names already present in the table.
    has_pending_work = False  # Existing generate, queued, or failed entries.
    table_end = header_index + 2  # Insertion point after the header and separator.
    table_is_contiguous = True  # True until the first blank or non-table line.
    for index, line in enumerate(lines[header_index + 2 :], start=header_index + 2):
        if not line.strip().startswith("|"):
            table_is_contiguous = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == len(headers):
            existing_names.add(cells[headers.index("filename")].casefold())
            status = cells[headers.index("status")].casefold()  # Existing topic status.
            if status in {"generate", "queued", "failed"}:
                has_pending_work = True
            if table_is_contiguous:
                table_end = index + 1

    topic_files = sorted(TOPIC_DIR.glob("*.md"), key=lambda path: path.name.casefold())  # Topic files, in stable order.
    added: list[str] = []  # Filenames newly appended to the queue.
    for topic_file in topic_files:
        filename = topic_file.name  # Queue filename for this topic.
        if filename.casefold() in existing_names:
            continue

        values = [""] * len(headers)  # Empty values for all queue columns.
        values[headers.index("filename")] = filename
        # Start one new topic only when no active, waiting, or failed work exists.
        status = "queued" if has_pending_work or added else "generate"
        values[headers.index("status")] = status
        new_row = "| " + " | ".join(values) + " |\n"  # Formatted queue table row.
        lines.insert(table_end, new_row)
        table_end += 1
        existing_names.add(filename.casefold())
        added.append(filename)
        has_pending_work = True

    if added:
        QUEUE_FILE.write_text("".join(lines), encoding="utf-8")
    return added

# Synchronize topic files; return an exit code
def main() -> int:

    added = sync_queue()
    if added:
        print("Added to queue: " + ", ".join(added))
    else:
        print("Queue is already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
