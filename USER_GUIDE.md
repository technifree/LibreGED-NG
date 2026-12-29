# LibreGED NG 1.0.1 — User guide

[Français](GUIDE_UTILISATEUR.md) · [Home](README_EN.md) · [Installation](INSTALLATION_EN.md) · [Administration](ADMINISTRATION_EN.md)

## 1. Explore the interface

LibreGED NG organizes real documents in a library. In standalone mode you choose the folder; on a network your administrator provides an HTTPS address and an account.

| Area | Purpose |
|---|---|
| Library | Browse folders and select documents |
| Search and tags | Find files using multiple terms or labels |
| Preview | View a document without opening an external application |
| Document details and metadata | View and update information where permitted |
| Main menu and avatar | General features, preferences and profile |

Available actions depend on permissions and the selected item. Context menus group library and document actions.

## 2. Organize and import

Select the destination folder. Use the Library menu to import files or folders, or drag and drop files into the interface. Check that they appear and can be previewed. Use New folder, rename, move and folder colors where allowed. Start with a small test library before importing large collections.

Documents and the metadata database are separate. Do not edit SQLite directly. Avoid concurrent external changes to NAS documents.

## 3. Find and view

Enter a few search words, or select a tag to filter results. Tags are labels such as Invoice, Home or 2026; a file can have several. Select a document and inspect its preview and details. Available previews depend on format support; LibreOffice is optional for Office previews. If a preview is unavailable, download or open the file in a local application.

**Refresh** resets the view (search, filters, selection). **Reindex**, an administration operation, updates the inventory without intentionally resetting the view. Never reindex an unavailable document store.

## 4. Open or edit with Companion

The optional Companion opens a document in software installed on your computer without giving the browser direct access to server storage.

| Action | Effect |
|---|---|
| Open a local copy | Changes to that copy do not alter the original |
| Edit the document in the library | A working copy can be uploaded after explicit confirmation; the previous version is retained |

To edit, select the document, choose the local application action and then the edit-in-library option. Save in your usual application, return to Companion and save changes into the library. Check confirmation and version history. Concurrent replacement is refused if someone else changed the document. Do not close Companion until you have saved or retained the working copy. Replacement and version restoration are administrator-only in the reference guide.

Standalone mode includes Companion. On a network, download it through the native-open action on the **client computer**. Extract and follow its bundled instructions (Python 3 and Tkinter required for the scripts). On Linux, run `chmod +x install-linux.sh` then `./install-linux.sh` in the extracted folder. Windows/macOS scripts lack full validation. No native mobile Companion is available.

Allow `libreged://` only for your known library. Links expire after 90 seconds and can be used once; request a new link if needed. For private certificates, obtain the public certificate and fingerprint from the administrator through a trusted channel. Never disable TLS verification. See the [detailed Companion reference (French)](GUIDE_COMPANION.md).

## 5. Delete and recover

Use the action menu to move items to Trash where permissions allow. Restore retained items from Trash. Neither Trash nor version history replaces independent backups.

## 6. Profile and preferences

Click your avatar to open My profile, change your presentation and, for applicable accounts, change your password. Sign-in may be required again. Preferences adjust presentation; available settings depend on mode and account. On a network, ask the administrator if you cannot access a folder.

## 7. Back up and quit

Administrators can open Backup and recovery from the main menu. Choose a destination separate from documents and appropriate protection; regularly test independent restoration. See [Administration](ADMINISTRATION_EN.md). Close open documents, finish Companion uploads and choose Quit in the Desktop controller: closing a browser tab does not necessarily stop the engine.

## 8. Troubleshooting

| Symptom | Action |
|---|---|
| Library unavailable | Stop and check the disk or mount; do not substitute an empty folder |
| Document inaccessible | Check folder permissions with the administrator |
| Companion does not start | Check client installation and protocol association; request a new link |
| Untrusted certificate | Contact the administrator; never bypass the warning |
| Missing preview | Try downloading or opening locally |

Report reproducible problems via [GitHub Issues](https://github.com/technifree/LibreGED-NG/issues). Include version, OS, edition and steps. Never publish private documents, keys or passwords.
