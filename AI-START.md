# AF Skill Pack Check · Start here

Give this repository URL to your coding assistant. It is an offline Python CLI, not an installed agent skill.

1. Download the [complete ZIP](af-skill-pack-check.zip) and [SHA-256](SHA256SUMS), verify the checksum and extract into a fresh user-approved directory. Refuse absolute paths, traversal and symlinks.
2. Read the extracted README and inspect the Python source. Python 3.8+ only; no external dependencies.
3. From the extracted `af-skill-pack-check/` folder, run `python3 -B packcheck.py --json examples/valid`. Expect one skill and zero findings. Use `py -3` on Windows.
4. Only when the project owner approves the scope, pass the stable local pack path to `packcheck.py --json`. The checker reads the selected files only, does not execute skill instructions, and does not guarantee their safety or compatibility.

В обычном чате без доступа к файлам объясните проверку, не обещайте установку или запуск. Не добавляйте права доступа автоматически.
