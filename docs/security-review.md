# Security review: 1.0.0 to 1.0.1

Reviewed 2026-12-20 before the first public release. The 1.0.0 code is the first commit on the `build/v1.0.1` branch, so the diff against it shows exactly what changed.

## Fixed
| # | Problem in 1.0.0 | Why it mattered | Fix in 1.0.1 |
|---|---|---|---|
| 1 | The summary prints bar characters. On a Windows console using a legacy code page, printing them raised `UnicodeEncodeError`. | Windows users saw a crash after every build (the files were written, but the run looked failed). | The CLI switches its output to UTF-8 (with replacement) when the console isn't UTF-8. Test: `test_cli_does_not_crash_on_a_legacy_windows_console`. |
| 2 | A product named after a Windows device (CON, NUL, COM1, LPT1, AUX) produced a folder Windows can't create. Very long names weren't capped. | Build failure on Windows; awkward paths elsewhere. | Reserved names get " (product)" appended; folder names are capped at 100 characters. Tests in `tests/test_hardening.py`. |
| 3 | `SKILL.md` told Claude to run `python3`, which usually doesn't exist on Windows. | The skill failed on Windows unless Claude guessed. | `SKILL.md` now says to use `python` or `py -3` on Windows, and what to tell the user if Python is missing. |
| 4 | Tests relied on the platform's default encoding and on an import hook removed in Python 3.12. | 7 tests failed on Windows and on Python 3.12, hiding real problems. | Tests read and spawn with UTF-8; the "no ReportLab" test blocks the import with `sys.modules`. |

## Checked and fine
- **Spec loading** uses `yaml.safe_load` (no object construction) or `json.loads`.
- **No network, no subprocess, no `eval`/`exec`** anywhere in the engine.
- **Output paths:** folder names strip path separators and control characters, and leading or trailing dots, so `../../etc` becomes `-..-etc` inside the output folder. File names inside it come from a strict slug.
- **PDF text:** everything from the spec is XML-escaped before it reaches ReportLab, so a spec can't inject markup.
- **No secrets, personal data or client names** in the code or history (Labs scan, full history).

## Evidence
- `python -m pytest`: 111 pass on Windows with Python 3.12 (99 original, 12 new). The 12 new tests fail on 1.0.0 (7 of them) and pass on 1.0.1.
- The bundled demo builds a 10-page PDF, Markdown, JSON and spec; page one is `docs/images/screenshot.png`.
