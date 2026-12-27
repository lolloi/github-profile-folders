# GitHub Profile Folders

**Your repositories, in folders, on your GitHub profile.**

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-school-dark.svg"><img src="docs/folders-school-light.svg" width="190" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-apps-dark.svg"><img src="docs/folders-apps-light.svg" width="190" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-ai-dark.svg"><img src="docs/folders-ai-light.svg" width="190" alt="AI folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/folders-experiments-dark.svg"><img src="docs/folders-experiments-light.svg" width="190" alt="Experiments folder"></picture>
</p>

GitHub shows six pinned repositories and one long list. This puts folders on your profile README:
visitors see what you make at a glance, and a click opens the folder. They install nothing.

*The repositories in these pictures are made up.*

## Set it up

You need a [profile README](https://docs.github.com/en/account-and-profile/how-tos/profile-customization/managing-your-profile-readme):
a public repository with the same name as your username.

**1.** In that repository, add `.github/workflows/profile-folders.yml`:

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

**2.** Open the **Actions** tab, choose **Profile folders** and press **Run workflow**.

That's it. The first run looks at your public repositories and proposes the folders: repositories
that share a topic, families of names (`menu-*`), then languages. A repository with no topics is
read by its description: if it says "game" it joins the folder of the `game` topic, and three
descriptions that share a word make a folder of their own. It writes the folders to `folders.toml`
and puts them at the end of your README. After that it runs every day, so new repositories find
their folder on their own.

To put the folders somewhere else in your README, add these two lines there:

```html
<!-- profile-folders:start -->
<!-- profile-folders:end -->
```

## Your folders

`folders.toml` is yours: change it and the folders follow. The action never rewrites it.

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

  [[folder.folder]]                # a folder inside School
  name = "Physics"
  repos = ["physics-*"]

[[folder]]
name = "Rust things"
color = "green"
languages = ["Rust"]
```

| Setting | What it does |
|---|---|
| `style` | `folders` (default), `cards` or `pixel` |
| `name` | The folder's name |
| `color` | `blue`, `orange`, `purple`, `green`, `red`, `pink`, `yellow` or `gray` |
| `repos` | Repository names; `*` matches anything (`"menu-*"`) |
| `topics` | Every repository with one of these GitHub topics |
| `languages` | Every repository whose main language is one of these |
| `about` | Every repository whose description has one of these words (`"game"` also finds "games") |
| `[[folder.folder]]` | A folder inside the folder above it, up to four levels deep |

- A repository can be in more than one folder. Inside one folder it shows once: in the deepest
  folder that takes it, and in the first one when two folders side by side both do.
- Repositories you name come first, in your order; the others follow by stars.
- Forks, and the profile repository itself, appear only if you name them.

## Styles

`style = "cards"`

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-school-dark.svg"><img src="docs/cards-school-light.svg" width="390" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-apps-dark.svg"><img src="docs/cards-apps-light.svg" width="390" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-ai-dark.svg"><img src="docs/cards-ai-light.svg" width="390" alt="AI folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/cards-experiments-dark.svg"><img src="docs/cards-experiments-light.svg" width="390" alt="Experiments folder"></picture>
</p>

`style = "pixel"`

<p>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-school-dark.svg"><img src="docs/pixel-school-light.svg" width="190" alt="School folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-apps-dark.svg"><img src="docs/pixel-apps-light.svg" width="190" alt="Apps folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-ai-dark.svg"><img src="docs/pixel-ai-light.svg" width="190" alt="AI folder"></picture>
<picture><source media="(prefers-color-scheme: dark)" srcset="docs/pixel-experiments-dark.svg"><img src="docs/pixel-experiments-light.svg" width="190" alt="Experiments folder"></picture>
</p>

Every style is drawn for GitHub's light and dark themes; GitHub shows the right one.

## Browser extension

The profile README shows the folders to everyone. The extension, for those who want it, also
shows them where the repositories are: on the **Repositories** tab of any profile that uses
GitHub Profile Folders, above GitHub's own list, with folders that open and close.

<p><picture><source media="(prefers-color-scheme: dark)" srcset="docs/extension-dark.jpg"><img src="docs/extension-light.jpg" width="640" alt="A Folders box above the repository list: School is open and shows a Physics folder and two repositories"></picture></p>

It is for Chrome and browsers built on it, and is not in the Chrome Web Store yet. To install it:
download this repository, open `chrome://extensions`, turn on **Developer mode**, press
**Load unpacked** and choose the [`extension`](extension) folder.

What it does, exactly: on a profile's Repositories tab it asks GitHub for one public file,
`profile-folders/folders.json` in that profile's repository, and draws it. It has no account, sends
nothing anywhere else, and never changes a page that has no folders.

## Good to know

- **Public repositories only.** Private ones are never read or shown.
- In your profile repository it writes `folders.toml` (only if you have none), the block between
  the two markers in `README.md`, and the `profile-folders/` directory. Nothing else.
- It uses the workflow's own token. No account, no server, no tracking.
- The pages show stars and descriptions, so when those change the action commits the update to
  your profile repository, at most once a day.
- It does not change GitHub's own Repositories tab for people without the extension: only GitHub
  could do that.

## Try it on your computer

Needs Python 3.11 or newer, nothing else.

```bash
python3 folders.py --user YOUR_NAME --suggest
```

prints the folders it would propose for you, and changes nothing. To build everything, run it
inside a copy of your profile repository, without `--suggest`.

Tests: `python3 -m unittest discover -s tests` and `node --test`.

## License

[MIT](LICENSE). Not affiliated with GitHub.
