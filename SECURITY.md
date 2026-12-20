# Security

## Reporting a problem
Please use GitHub's **private vulnerability reporting**: the "Report a vulnerability" button under this repo's Security tab. Please don't open a public issue for a security problem.

I'll read it as soon as I can. This is a free, spare-time project, so I can't promise a response time.

## What Version Scoper touches
- **Reads** only the spec file you point it at (YAML, loaded with `yaml.safe_load`, or JSON).
- **Writes** one folder, named after the product, inside the output folder you choose. Folder names are cleaned so they can't escape that folder.
- **Never** opens a network connection, runs shell commands, or loads code from the spec.
- The skill's instructions (`SKILL.md`) tell Claude to run only the bundled engine and not to install anything.
