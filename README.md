# Version Scoper

A free Claude Code skill. Describe a product in plain words, and it turns that into a scored release plan, v0.1 to v2.0, as a PDF, a Markdown doc and a JSON file. I built it to scope my own projects, and I'm giving it away.

![A versioning map made by the skill (sample product)](docs/images/screenshot.png)
*Page one of the map for "Atlas Dispatch", the made-up sample product that ships with it.*

You type `/map-new-product` and ramble about your idea the way you'd explain it to a friend. Claude asks a few questions if it needs to, writes a spec, and the bundled engine does the planning math: it scores every capability, respects dependencies, fits the work to your team's real capacity, and says plainly what got cut and why. You get a folder named after your product with the map in three formats and the spec that made it.

## Get it (about 3 minutes)
1. You need [Claude Code](https://claude.com/claude-code) and Python 3.10 or newer.
2. Run `pip install pyyaml`. Add `pip install reportlab` too if you want the designed PDF; without it you still get a plainer PDF with the same content.
   - **On Windows:** use `py -m pip install pyyaml reportlab`. If a command says "Python was not found" and points to the Microsoft Store, turn off the fake shortcut: Settings → Apps → Advanced app settings → App execution aliases → switch off **python.exe** and **python3.exe**. Then open a new terminal.
3. Download `version-scoper-skill.zip` from the [latest Release](../../releases/latest).
4. Unzip it into your skills folder, so you end up with `map-new-product` inside it:
   - every project: `~/.claude/skills/` (on Windows, `C:\Users\<you>\.claude\skills\`)
   - one project only: `<your-repo>/.claude/skills/`
5. Start Claude Code and type `/map-new-product`, then describe your product. A few sentences is enough.

Want to see it before trying your own idea? Run `python ~/.claude/skills/map-new-product/scripts/build_map.py demo` to build the sample.

## Do I need an account or a key?
No extra one. It runs inside Claude Code, which you already pay for or use, and the planning engine runs on your own computer.

## What it sends, and where
The skill itself sends nothing anywhere. Your product description goes to Claude the same way anything you type in Claude Code does. The planning, the PDF and the files all happen on your computer. Details: [PRIVACY.md](PRIVACY.md).

## Good to know
- It's a planning aid, not an oracle. The scores are only as good as the estimates in the spec, and every guess Claude makes is listed under "assumptions" so you can fix it and rebuild.
- Rebuilding is cheap: edit the spec YAML and run `build` again. [docs/how-it-works.md](docs/how-it-works.md) explains the scoring, the release ladder and how to track a product after the first map.
- Found a bug or a confusing result? Open an issue with the spec file (leave out anything private).

## Please read
Version Scoper is a free project from Rutledge Logic. It is not made or endorsed by Anthropic; Claude and Claude Code are Anthropic's. It is provided as is, without warranty (see [LICENSE](LICENSE)).

## For developers
- `python -m pytest` runs the engine's tests (`pip install pytest pymupdf reportlab pyyaml` first).
- `npm test` runs the Labs guard tests in `tests/labs.test.mjs`. Keep those.
- The engine also works without Claude: `python .claude/skills/map-new-product/scripts/build_map.py --help`.
- [docs/security-review.md](docs/security-review.md) lists what was checked and fixed before the first public release.
- Found a security problem? See [SECURITY.md](SECURITY.md).

## License
MIT. Built by Ryan at [Rutledge Logic](https://rutledgelogic.com). Free to use and change.
