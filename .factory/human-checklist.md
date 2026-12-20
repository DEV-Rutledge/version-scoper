# Itz's checklist for Version Scoper

Claude does everything up to an open PR. These steps are yours, because they make things public or can't be undone.

- [ ] 1. **Read the evidence** in the PR: scan result (PASS), tests, screenshots at 390px and 1280px, anything flagged "to read".
- [ ] 2. **Try it yourself** once, the way a stranger would: follow the README's "Get it" steps from a fresh download.
- [ ] 3. **Merge the PR** when `ci` and `secret-scan` are green.
- [ ] 4. **Repo settings** (first time only): ruleset on `main` requiring `ci` and `secret-scan`; secret scanning and push protection; private vulnerability reporting; Dependabot alerts.
- [ ] 5. **Tag the release:** `git tag v0.1.0 && git push origin v0.1.0` (must match package.json). The release workflow builds `version-scoper-skill.zip`.
- [ ] 6. **List it:** add the `rutledge-free` topic in the repo's About box. Within an hour it's on labs.rutledgelogic.com. Remove the topic to unlist.
- [ ] 7. **Look at the card** on the Labs site: screenshot, pitch, Download button.
