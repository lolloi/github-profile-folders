# GitHub Profile Folders

**Your repositories, in folders, on your GitHub profile.**

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-school-dark.svg"><img src="docs/folders-school-light.svg" width="190" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-apps-dark.svg"><img src="docs/folders-apps-light.svg" width="190" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-ai-dark.svg"><img src="docs/folders-ai-light.svg" width="190" alt="Ai folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-experiments-dark.svg"><img src="docs/folders-experiments-light.svg" width="190" alt="Experiments folder"></picture>
</p>

GitHub shows six pinned repositories and one long list. This puts folders on your profile README:
visitors see what you make at a glance, and a click opens the folder. They install nothing.

*The repositories in these pictures are made up.*

## Set it up

You need a [profile README](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme):
a public repository with the same name as your username.

**1.** In that repository, add `folders.toml`:

```toml
style = "folders"   # or "cards", or "pixel"

[[folder]]
name = "Apps"
color = "orange"
repos = ["tiny-timer", "menu-*"]   # exact names, or * for "anything"

[[folder]]
name = "School"
color = "blue"
topics = ["school"]                # every repository with this GitHub topic

[[folder]]
name = "Rust things"
color = "green"
languages = ["Rust"]
```

**2.** Add `.github/workflows/profile-folders.yml`:

```yaml
name: Profile folders
on:
  workflow_dispatch:
  schedule:
    - cron: "17 5 * * *"
  push:
    branches: [main]
    paths: [folders.toml]
permissions:
  contents: write
jobs:
  folders:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: lolloi/github-profile-folders@v1
```

**3.** Open the **Actions** tab, choose **Profile folders** and press **Run workflow**. Done.

The folders go at the end of your README. To put them somewhere else, add these two lines there:

```html
<!-- profile-folders:start -->
<!-- profile-folders:end -->
```

It runs again every day, so new repositories find their folder on their own.

## Styles

`style = "cards"`

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-school-dark.svg"><img src="docs/cards-school-light.svg" width="390" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-apps-dark.svg"><img src="docs/cards-apps-light.svg" width="390" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-ai-dark.svg"><img src="docs/cards-ai-light.svg" width="390" alt="Ai folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-experiments-dark.svg"><img src="docs/cards-experiments-light.svg" width="390" alt="Experiments folder"></picture>
</p>

`style = "pixel"`

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-school-dark.svg"><img src="docs/pixel-school-light.svg" width="190" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-apps-dark.svg"><img src="docs/pixel-apps-light.svg" width="190" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-ai-dark.svg"><img src="docs/pixel-ai-light.svg" width="190" alt="Ai folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-experiments-dark.svg"><img src="docs/pixel-experiments-light.svg" width="190" alt="Experiments folder"></picture>
</p>

Every style has a light and a dark version; GitHub shows the right one.

## Settings

| Setting | What it does |
|---|---|
| `style` | `folders` (default), `cards` or `pixel` |
| `name` | The folder's name |
| `color` | `blue`, `orange`, `purple`, `green`, `red`, `pink`, `yellow` or `gray` |
| `repos` | Repository names; `*` matches anything (`"menu-*"`) |
| `topics` | Every repository with one of these GitHub topics |
| `languages` | Every repository whose main language is one of these |

A repository can be in more than one folder. Repositories you name come first, in your order; the
others follow by stars. Forks appear only if you name them.

## Good to know

- **Public repositories only.** Private ones are never read or shown.
- It writes only the block between the two markers and the `profile-folders/` directory.
- It uses the workflow's own token. No account, no server, no tracking.
- It does not change GitHub's own Repositories tab: only GitHub can do that.

## Try it on your computer

Needs Python 3.11 or newer, nothing else. In a copy of your profile repository:

```bash
python3 /path/to/github-profile-folders/folders.py --user YOUR_NAME
```

Tests: `python3 -m unittest discover -s tests`

## License

[MIT](LICENSE). Not affiliated with GitHub.
