# Itz's checklist for Version Scoper

Claude created the repo **private** and opened the PR. Nothing is public until step 5.

- [ ] 1. **Read the evidence** in the PR: scan PASS, 111 + 5 tests, `docs/security-review.md`, the screenshot.
- [ ] 2. **Try it once** like a stranger: follow the README's "Get it" steps (unzip into `~/.claude/skills/`, run `/map-new-product`). Python is now installed on this PC.
- [ ] 3. **Merge the PR** when `ci` and `secret-scan` are green.
- [ ] 4. **Tag the release:** `git tag v1.0.1 && git push origin v1.0.1` (Claude can do this on your OK). The release workflow builds `version-scoper-skill.zip`.
- [ ] 5. **Go public and list it:** Settings → Change visibility → Public. Then turn on private vulnerability reporting, secret scanning and push protection, Dependabot alerts, and a ruleset on `main` requiring `ci` and `secret-scan`. Add the `rutledge-free` topic. It shows on labs.rutledgelogic.com within an hour.
- [ ] 6. **Look at the card** on the Labs site: screenshot, pitch, Download button.
