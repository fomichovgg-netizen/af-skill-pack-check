# AF Skill Pack Check

**An offline preflight before you share a skill pack.** Find a broken relative link, a renamed skill that no longer matches its folder, or an optional manifest that forgot a file. Python 3.8+, standard library only. Nothing is installed or executed from the pack.

**Проверка пака перед публикацией.** Утилита находит битые ссылки в `SKILL.md`, расхождения имени с каталогом и лишние или пропущенные записи в манифесте. Без сети, установки зависимостей и запуска чужих инструкций.

## Download · Скачать

[Complete ZIP (examples, tests, and source)](af-skill-pack-check.zip) · [SHA-256](SHA256SUMS) · 44 offline tests passed · 0.1.1

Extract the complete ZIP into a new directory and open its `af-skill-pack-check/` folder. This repository page includes the CLI source; the complete ZIP contains the nested examples and tests. Verify SHA-256 before running.

Распакуйте полный архив в отдельный каталог. В нём уже есть примеры и тесты. Перед запуском сверьте контрольную сумму.

## Run · Запуск

From the extracted complete ZIP / из каталога распакованной утилиты:

```sh
python3 packcheck.py examples/valid
python3 packcheck.py --json /path/to/your/pack
python3 -B -m unittest discover -s tests -v
```

On Windows use `py -3` instead of `python3`. An accepted sample prints `1 skill(s), 0 issue(s)`. Exit **0** = clean under this profile; **1** = findings or unreadable inputs; **2** = bad CLI arguments. JSON emits `ok`, `skills_checked` (entries attempted), and `issues` with code, path, message and a line number when available. Diagnostics go to stdout; CLI misuse goes to stderr. The report retains at most 4096 findings plus a truncation marker.

**Windows:** замените `python3` на `py -3`. При ошибке ссылки отчёт покажет путь и номер строки. Для CI достаточно запускать команду при каждом изменении пака: код возврата 1 остановит шаг.

## Supported layout · Структура

- One `SKILL.md` at the supplied root, **or** one per immediate `skills/<slug>/` folder. If `skills/` exists, collection mode takes precedence. No recursive project scan.
- Required front matter: literal single-line `name:` and `description:` enclosed by `---` lines. Name: lowercase ASCII letters/digits and single hyphens, ≤64 characters. Windows reserved device names are rejected. In a collection it must match the directory name. Quote scalars containing a colon followed by whitespace or end of line. Additional metadata is ignored, not interpreted.
- Optional `examples/valid/skill-pack.json` is this tool's own index, **not** a Codex or Claude requirement. Version must be integer 1; each discovered skill must occur exactly once. Unexpected keys and files are errors.
- Example skill `examples/valid/skills/review-copy/SKILL.md` → shared checklist `examples/valid/checklist.md`. To see a real error, copy the example and rename the checklist without changing its link.

## Boundaries · Ограничения

Checks simple inline Markdown links and images in instruction bodies: `[guide](ref.md)` and `[guide](<my guide.md> "title")`. Local destinations must be ordinary files inside the selected pack; relative parent paths are allowed only within the pack. Decodes one round of percent-encoding. Relative local destinations longer than 2048 characters are reported, not silently skipped. Reserved COM/LPT device names include the Windows superscript digits ¹, ² and ³; see [Microsoft naming rules](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file). HTTP(S), mail, query-only links and fragments are not checked. Ignores fenced/indented code and simple single-backtick spans.

This is **not** a full YAML or CommonMark parser, an installer, a general security scanner, or evidence that a skill works in a particular agent. Reference-style links, HTML, multiline links, nested brackets/parentheses, labels longer than 512 characters, complex quoting and anchors are not validated. Use a stable local checkout, not a directory being concurrently replaced. Symlinks and Windows reparse points are rejected on inspected paths, but this is not an OS sandbox. No target contents are read when checking links.

Проверяется ограниченный переносимый формат, не весь YAML/Markdown. Валидатор не подтверждает работоспособность навыка в конкретной модели и не проверяет безопасность самих инструкций. Работайте с неподвижной локальной копией. Пределы: 128 навыков, 1024 записи внутри `skills/`, 128 КиБ на читаемый файл, 256 распознанных ссылок на навык, до 2048 символов в локальном адресе. Учитываются имена устройств Windows с надстрочными цифрами ¹, ² и ³. Отчёт ограничен 4096 замечаниями и отметкой о сокращении.

[MIT](LICENSE)
