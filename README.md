# Disk Map AI

**English** · [简体中文](README.zh-CN.md)

Find large files on an interactive disk map. Right-click a folder to ask your AI assistant what it contains and how to review it safely.

**macOS · Windows · Codex · Claude Code · WorkBuddy · MIT**

## Install and run

Paste this into your agent:

```text
Install and run https://github.com/rockeymen/disk-map-ai using your own CLI. Scan my system drive and open the local map. Do not delete files.
```

For a smaller scan, replace “my system drive” with “only my Downloads folder”. The first scan can take several minutes. The local link stays active for 60 minutes by default.

The map and AI replies follow your browser language. Terminal messages follow your system language. Chinese locales use Simplified Chinese. Other locales use English. Refresh the page after changing your browser preference.

## Explore your disk

![Disk usage treemap and AI review of a browser cache](docs/map-en.png)

- Larger blocks use more space. Click to zoom in and press Esc to go up. Right-click to reveal an item in Finder or File Explorer, copy its path, or ask for an AI review.
- Cleanup tips prioritize large items and Trash. Red shading marks areas to inspect. Some of that data may need to stay.
- **Refresh** checks for removed items and updates free space. **Rescan** picks up new files and size changes. Stop a rescan at any time to keep the last complete map.

## Changes

The first AI request asks whether the current CLI may receive the selected name and up to 1,000 direct child names, types and sizes per batch, largest first. Any remainder includes counts and known totals. Each review or follow-up may make up to three extra CLI calls to page through the selected snapshot or descend into its subfolders, using additional quota. Cancel sends nothing. The choice lasts for this service session unless you check “Don’t ask again” to save it locally per host. Use Name sharing to revoke permission. Follow-up text goes to the CLI as entered. File contents and absolute paths are not automatically sent. Codex Cleanup shows processing progress, elapsed time and verified results.

Changes sorts by signed growth first. Click Change to reverse the order. With AI enabled, select AI analysis on a row to send approved names and categories, plus before/after sizes to the host CLI. Follow up in the shared conversation on the right. Codex Cleanup supports selecting multiple eligible chats within a project. Verify the list and type the confirmation phrase before deletion.

Switch between Disk Map, Changes and Codex Cleanup (when available) at the top left. The map depth and suggestion controls sit beside the breadcrumb. Select an earlier scan, filter by growth or decrease, search paths and drill into folders. The first scan sets a baseline. A successful rescan adds a record. Refresh does not.

The local server keeps the last six summaries per root path, including paths, sizes, types and timestamps. Scans over 10,000 items retain entries ≥ 2 MB and some read errors. Missing entries may be absent, smaller or inaccessible, so their changes are estimates. Folder sizes include descendants. To clear history, stop the server and remove `~/Library/Application Support/DiskMapAI/history` on macOS or `%LOCALAPPDATA%\DiskMapAI\history` on Windows. Offline HTML contains only one map.

## Codex Cleanup

![Codex chat storage by project and conversation](docs/codex-en.png)

Review local chat storage by project and conversation. Delete individual chats or the eligible chats in one project. Review the selection and type **DELETE CHATS** to confirm. **Chat deletion is permanent. Project files stay intact.**

This tool appears when Codex launches a scan of the system volume or Codex home. It requires a compatible local Codex index and deletion API. Both screenshots use fictional data and a sample AI response.

## Agent and manual setup

When the user asks to install and run, clone this repository into a fresh temporary directory, inspect the source, and run the command for the current host from the repository root. For manual setup, run `git clone https://github.com/rockeymen/disk-map-ai.git` and `cd disk-map-ai` first.

| Host | Install and launch |
| --- | --- |
| Codex | `python3 -B install.py --agent codex --run` |
| Claude Code | `python3 -B install.py --agent claude --run` |
| WorkBuddy | `python3 -B install.py --agent workbuddy --run` |

On Windows use `py -3` or `python` in place of `python3`. Append `--root "absolute path"` to limit the scan. Omit `--run` to install only. Keep the terminal session running, open the printed loopback URL locally and give the user the link. Do not overwrite a different installation. For subsequent launches see [SKILL.md](SKILL.md).

## Requirements and privacy

On macOS, the map checks the current user’s Trash on the startup disk first. If unavailable, it asks Finder for totals, which may include external drives. macOS may ask for permission to control Finder. Windows queries the current user’s Recycle Bin across drives and falls back to File Explorer. A nonzero size with zero items is flagged for review. Missing sizes stay unknown.

- Python 3.9+ with the standard library and a modern browser supporting DecompressionStream. macOS scans the APFS data volume. Windows scans one drive at a time using native Python. Windows paths have been simulated. Native Windows testing is still pending.
- The disk scan reads filesystem metadata locally. Keep snapshots, offline HTML and private links confidential. Permissions, shared blocks and changes during scanning affect totals.
- Browsing requires no model calls. An AI review sends approved names, category labels and sizes through your host CLI. Follow-ups include your question and recent conversation context. Account usage charges may apply. Keep sensitive information out of prompts.
- AI features require a compatible, signed-in CLI. The map works without it. Your host may ask for permission to install, access folders or start a local service.

[Download ZIP](https://github.com/rockeymen/disk-map-ai/archive/refs/heads/main.zip) · [MIT License](LICENSE)
