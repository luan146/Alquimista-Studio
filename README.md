<div align="center">

# 🧪 ALQuimista Studio

### Turn knowledge bases into clean, portable Markdown — without building scripts or fighting the terminal.

Paste a source URL, connect, choose the pages you want, and export structured content ready for **AI, RAG, NotebookLM, Obsidian, offline archives, or any Markdown-based workflow**.

[![ALQuimista quality](https://github.com/luan146/Alquimista-Studio/actions/workflows/quality.yml/badge.svg)](https://github.com/luan146/Alquimista-Studio/actions/workflows/quality.yml)
[![Release](https://img.shields.io/github/v/release/luan146/Alquimista-Studio)](https://github.com/luan146/Alquimista-Studio/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/luan146/Alquimista-Studio/total)](https://github.com/luan146/Alquimista-Studio/releases)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![PySide6](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-6E7781)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

> 🌐 **Read this README in:** [English](README.md) · [Português (Brasil)](README.pt-BR.md) · [Español](README.es.md)

➡️ [Download the latest release](https://github.com/luan146/Alquimista-Studio/releases/latest) · [View all releases](https://github.com/luan146/Alquimista-Studio/releases)

**Current release: `0.9.5`** · Windows Installer and Portable ZIP use the same version.

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="ALQuimista Studio dashboard" width="100%">
</p>

---

## ✨ What is ALQuimista Studio?

**ALQuimista Studio is a desktop application for extracting, selecting, converting, and organizing content from knowledge platforms through a visual workflow.**

The goal is simple: make knowledge extraction accessible even to people who do not want to write scripts, remember CLI commands, or manually copy hundreds of pages.

With ALQuimista, the normal workflow is:

```text
Paste a URL
    ↓
Connect to the source
    ↓
Choose spaces and pages
    ↓
Customize the Markdown
    ↓
Extract and consolidate
    ↓
Use the result anywhere
```

Your exported content remains portable instead of being locked to a specific AI platform.

---

## 🚀 Why use it?

| | ALQuimista Studio |
|---|---|
| 🖥️ **Visual workflow** | Normal usage happens through the desktop interface — no extraction commands required. |
| 🎯 **Selective extraction** | Choose exactly which spaces, sections, folders, and pages you want. |
| 📝 **Markdown-first** | Convert knowledge into a portable format that works across many tools. |
| 🧠 **AI-ready** | Prepare content for AI assistants, RAG pipelines, NotebookLM, and other context-based workflows. |
| 🗂️ **Knowledge-friendly** | Use exported Markdown in tools such as Obsidian or keep it as an offline archive. |
| 🔎 **Traceable output** | Preserve source URLs, hierarchy, metadata, timestamps, and SHA-256 hashes. |
| 🔄 **Incremental synchronization** | Compare sources, detect new/updated/removed items, and download only what changed. |
| ☁️ **Google Drive publishing** | Publish consolidated packages as Google Docs and update them in-place (same `file_id`) for effortless NotebookLM sync. |
| 🔐 **Security-aware** | API secrets are kept out of project files, and browser sessions are handled separately. |

---

## 🧭 How it works

In the interface these stages appear as **Home + 5 steps** in the sidebar (Sources, Selection, Output, Run, Results), each marked ✓ when done, with a **Next** button at the bottom. **Home** shows the project status, the next step and recent projects; the last project reopens on startup. Shortcuts: Ctrl+N/O/S (new, open, save), Ctrl+1…5 (steps), F5 (run). Drop a URL, file or folder on the window to add a source; in Selection, check **Whole** to take an entire space and double-click a page to see its real Markdown. To try it without credentials: **Settings → Open sample project**.

### 1. 📚 Add a knowledge source

Paste a URL and let ALQuimista identify the platform and prepare the source configuration.

<p align="center">
  <img src="docs/screenshots/sources.png" alt="Adding knowledge sources in ALQuimista Studio" width="95%">
</p>

### 2. 🔐 Choose how to connect

Use public access or, when required by the platform, configure authentication for the source.

<p align="center">
  <img src="docs/screenshots/connection.png" alt="Connection and authentication screen" width="88%">
</p>

### 3. 🗃️ Browse spaces and select only what matters

Navigate through containers and hierarchical pages, then mark the exact content you want to extract.

<p align="center">
  <img src="docs/screenshots/selection-section.png" alt="Knowledge space selection" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/selection-pages.png" alt="Hierarchical page selection" width="100%">
</p>

### 4. ✍️ Customize the Markdown

Choose what should be preserved in the generated documents, including titles, original URLs, hierarchy, images, links, tables, code blocks, metadata, and more.

<p align="center">
  <img src="docs/screenshots/markdown.png" alt="Markdown customization and live preview" width="100%">
</p>

### 5. 📦 Consolidate for your workflow

Keep one Markdown file per page or group content into larger packages. Consolidation is useful for NotebookLM, RAG ingestion, archives, and other workflows where fewer files are easier to manage.

<p align="center">
  <img src="docs/screenshots/consolidation.png" alt="Markdown consolidation options" width="100%">
</p>

### 6. ⚗️ Review and run

Review the selected source, access mode, page count, output format, consolidation rules, and destination folder before starting the operation.

<p align="center">
  <img src="docs/screenshots/output.png" alt="Final review and extraction screen" width="100%">
</p>

---

## 🎯 What can I do with the exported content?

ALQuimista does **not** try to become another chatbot or lock your knowledge into one ecosystem. Its job is to turn remote knowledge into content you can keep and reuse.

```text
Confluence ─┐
GitBook ────┤
Zendesk ────┤
Notion ─────┼──► ALQuimista ───► Markdown / Packages ───► AI & knowledge tools
SharePoint ─┘
```

Typical destinations include:

- 🧠 AI assistants and context-based workflows
- 🔍 RAG ingestion pipelines
- 📓 NotebookLM source packages
- 🪨 Obsidian vaults
- 🗄️ Offline documentation archives
- 🔁 Documentation migration and reuse workflows
- 🧰 Custom automation built around Markdown files

---

## 🔌 Supported platforms

ALQuimista currently registers **28 runnable connectors** through a shared registry. The exact capabilities and authentication requirements depend on the platform.

| Platform | Integration | Status |
|---|---|---|
| **Confluence** | Official REST API | 🟢 Available |
| **Zendesk Guide** | Help Center API | 🟢 Available |
| **Notion** | Official API | 🟢 Available |
| **SharePoint Online** | Microsoft Graph API | 🟢 Available |
| **GitBook** | Official REST API | 🟢 Available |
| **Generic Web** | Public web pages | 🟢 Available |
| **Generic Docs / Frameworks** | `llms.txt`, Sitemap, Docusaurus, MkDocs, Mintlify | 🟢 Available |
| **Local files and folders** | Universal local document processor | 🟢 Available |
| **BookStack** | Official REST API | 🟢 Available |
| **GitHub Docs / Wiki** | Official GitHub API | 🟢 Available |
| **GitLab Docs / Wiki** | Official GitLab API v4 | 🟢 Available |
| **Freshdesk** | Solutions API and tickets | 🟢 Available |
| **Intercom** | Help Center and Support API | 🟢 Available |
| **Salesforce** | Knowledge and Service Cloud API | 🟢 Available |
| **HubSpot** | Knowledge Base and Service Hub API | 🟢 Available |
| **Help Scout** | Docs API | 🟢 Available |
| **Document360** | REST API | 🟢 Available |
| **Outline** | Knowledge Base API | 🟢 Available |
| **Helpjuice** | Knowledge Base API | 🟢 Available |
| **Guru** | Knowledge Cards API | 🟢 Available |
| **Slite** | Channels and Notes API | 🟢 Available |
| **MediaWiki** | Action API (`api.php`) | 🟢 Available |
| **ReadMe** | Documentation API | 🟢 Available |
| **WordPress** | REST API v2 | 🟢 Available |
| **Ghost** | Content API | 🟢 Available |
| **Strapi** | Headless CMS API | 🟢 Available |
| **Contentful** | Content Delivery API | 🟢 Available |
| **Sanity** | GROQ Query API | 🟢 Available |

> “Available” means the connector is registered, implemented, and runnable. API permissions, authentication, rate limits, pagination, search, and hierarchical discovery still vary by platform.

### 📁 Local documents to Markdown

The Local Files connector scans files and folders and sends each supported file to the appropriate processor. The current processor pipeline covers:

- PDF, including text extraction, page headings, metadata, and tables when the PDF backend exposes them;
- spreadsheets converted to Markdown tables (`.xlsx`, `.xlsm`, `.csv`, `.tsv`, and `.ods`);
- Word, PowerPoint, EPUB, HTML, images, plain text, and Markdown files.

Large files are bounded by the processor registry, and optional format dependencies fail explicitly when they are not available.

### 🔄 Incremental synchronization

The synchronization service can operate at selection, source, or project scope. It builds a plan from the remote inventory and the existing manifest, classifying items as **new, updated, unchanged, removed, failed, or preserved after an error**. Only changed documents are downloaded, remote removals are handled safely, attachments can be compared, and the operation writes a structured `sync_report.json` report. Consolidation can run automatically after a successful synchronization.

**Scheduled synchronization (Windows):** in **Settings → Scheduled project synchronization**, pick a time and click **Schedule**; the Task Scheduler then runs `"ALQuimista Studio.exe" --sync "<project.json>"` every day without opening the window. Sources with a token need **Remember on this computer**; sources with browser login use the saved session (log in again when it expires). Results go to `sync_report.json` and the technical log.

**Only what you selected:** new pages in the source join only when they sit under a selected page or in a space marked **Whole**, and they show up selected. Every synchronization with changes writes a readable summary to `sincronizacoes/YYYY-MM-DD_HHMMSS.md` (**See what changed** button), and the scheduled synchronization shows a Windows notification when something changes, fails, or access expires.

### 🧠 AI-ready output

NotebookLM and Claude/ChatGPT projects cannot open images or links that require sign-in. In new projects, by default:

- each image becomes `[Imagem: description — texto na imagem: …]`, with the text read by **Tesseract**, bundled with every package (the Linux `.deb` installs it as a dependency);
- in consolidated packages, a link to another extracted page becomes `text (ver «Title» em package.md)`.

The options live in **Output → Markdown** (*Images as text*, *Read the text inside images*) and **Output → Packages** (*Links between pages become references*). Existing projects keep their previous output.

### ☁️ Incremental Google Drive publishing (NotebookLM)

From **Results** (and after completing an **Incremental Synchronization**), **Publish to Google Drive** uploads consolidated packages directly as **Google Docs** using Desktop OAuth2 (PKCE + local loopback, with tokens stored via DPAPI):

- each published package is tracked in `drive_sync_state.json` by its Drive `file_id` and SHA-256 content hash;
- on subsequent runs, only changed packages are updated **in-place** (keeping the same `file_id`), so NotebookLM sources can be synced without deleting and re-uploading files manually.

---

## 📄 What does ALQuimista generate?

Depending on your configuration, an extraction can produce:

```text
ALQuimista_Base/
├── arquivos_soltos/              # Individual Markdown documents
├── arquivos_consolidados/        # Consolidated packages
├── manifesto_alquimista.json     # Extraction manifest and hashes
├── relatorio_execucao.json       # Execution report
└── ...
```

A generated Markdown document can preserve information such as:

```markdown
# How to configure a sale

**Original URL:** https://example.com/...
**Module:** POS
**Path:** Product Manual > POS > How to configure a sale
**Last updated:** 2026-07-26 15:00
**SHA-256:** 88fe2b8c...

## Technical content

The original page content is converted to Markdown here.
```

This makes the exported knowledge easier to trace back to its original source and easier to process later.

---

## ⚡ Quick start

### 1. For most users: download and run

Download → install or extract → open ALQuimista Studio.

| Platform | Package |
|---|---|
| 🪟 Windows | [Installer `0.9.5`](https://github.com/luan146/Alquimista-Studio/releases/latest/download/ALQuimista-Studio-windows-installer-0.9.5.exe) · [Portable ZIP `0.9.5`](https://github.com/luan146/Alquimista-Studio/releases/latest/download/ALQuimista-Studio-windows-portable-0.9.5.zip) |
| 🐧 Linux | [Installer .deb `0.9.5`](https://github.com/luan146/Alquimista-Studio/releases/latest/download/ALQuimista-Studio-linux-installer-0.9.5.deb) · [Portable tar.gz `0.9.5`](https://github.com/luan146/Alquimista-Studio/releases/latest/download/ALQuimista-Studio-linux-portable-0.9.5.tar.gz) |

➡️ [View all releases](https://github.com/luan146/Alquimista-Studio/releases)

The Windows Installer creates shortcuts and keeps preferences in the user
profile. The Portable package can be extracted and launched without
installation. On Linux (Ubuntu, Debian and derivatives), install the `.deb`
with `sudo apt install ./ALQuimista-Studio-linux-installer-*.deb`, or extract
the tarball and run the included `ALQuimista Studio` executable. No package
needs Python.

### 2. For developers: run from source

#### Windows

Clone the repository:

```powershell
git clone https://github.com/luan146/Alquimista-Studio.git
cd Alquimista-Studio
```

Install the application dependencies:

```bat
tools\install\instalar_windows.bat
```

If you also want interactive browser authentication:

```bat
tools\install\instalar_windows.bat --with-browser
```

Then launch ALQuimista:

```bat
abrir_completo.bat
```

After setup, the normal extraction workflow is handled through the graphical interface.

#### Linux

```bash
git clone https://github.com/luan146/Alquimista-Studio.git
cd Alquimista-Studio
chmod +x tools/install/instalar_linux.sh
./tools/install/instalar_linux.sh
python -m alquimista
```

For browser authentication support:

```bash
./tools/install/instalar_linux.sh --with-browser
```

---

## 🔐 Security and privacy

ALQuimista is designed to avoid storing sensitive authentication data inside project files.

- 🔑 API passwords and tokens remain in runtime memory and are not serialized into the project. With **Remember on this computer**, the token is stored outside the project, protected by Windows DPAPI.
- 🌐 Browser sessions are stored separately from project files and can be deleted by the user.
- 🛡️ On Windows, persisted browser session data is protected with Windows DPAPI.
- 🧹 Discovery cache stores metadata only — not document content or credentials.
- 🚫 URLs containing embedded credentials are rejected.
- 📝 Logging includes secret redaction for sensitive values such as tokens, passwords, cookies, and authorization headers.

> Always review the access policies and API permissions of the knowledge platform you connect to.

---

## 🧱 Project structure

<details>
<summary><strong>Show technical architecture</strong></summary>

<br>

```text
alquimista/
├── connectors/          # Platform integrations and shared HTTP
├── discovery/           # Universal web discovery
├── document_processing/ # PDF, spreadsheet and local-file processors
├── browser/             # Browser-assisted discovery and metadata cache
├── markdown/            # Transformation, metadata and rendering
├── services/            # Extraction, synchronization and consolidation
├── ui/                  # PySide6 desktop interface
├── models.py            # Data contracts
├── storage.py           # Atomic persistence and manifests
├── auth.py              # Authentication workflows
└── runtime.py           # Cancellation, progress and runtime state

tests/                # Automated test suite
docs/                 # Architecture, connector docs and screenshots
assets/               # Visual assets and icons
```

Project configuration and maintenance tools are grouped separately:

```text
config/               # Ruff, pytest, Python version and dependencies
packaging/            # PyInstaller specification
tools/                # Installation, build and legacy compatibility scripts
```

The main application flow is:

```text
Dashboard → Sources → Connection → Selection → Markdown → Consolidation → Review → Results
```

For a deeper code map, see [`MAPA.md`](MAPA.md) and the [`docs/`](docs/) directory.

</details>

---

## 🛠️ Development

<details>
<summary><strong>Development commands</strong></summary>

<br>

Install development dependencies on Windows:

```bat
.venv\Scripts\python.exe -m pip install -c config\constraints.txt -r config\requirements-dev.txt
```

Run the test suite:

```bat
.venv\Scripts\python.exe -m pytest -c config\pytest.ini
```

Run Ruff:

```bat
.venv\Scripts\python.exe -m ruff check --config config\pyproject.toml alquimista tests
```

Run mypy:

```bat
.venv\Scripts\python.exe -m mypy --config-file config\pyproject.toml alquimista
```

Build the Windows executable:

```bat
tools\build\gerar_executavel.bat
```

Build the versioned Windows Portable package and installer:

```powershell
.\tools\build\gerar_distribuicoes.ps1 -Version 0.9.5
```

The generated executable is written to:

```text
dist/ALQuimista Studio.exe
```

</details>

---

## ✅ Continuous integration

The repository includes a GitHub Actions workflow that automatically runs:

- dependency installation
- Ruff static checks
- mypy type checks
- Python compilation checks
- pytest
- Windows Portable and installer builds
- Linux Portable package build and archive validation

This helps catch regressions before changes are merged.

---

## 🤝 Contributing

Contributions, bug reports, connector improvements, and documentation fixes are welcome.

Before submitting a change:

1. Run the relevant tests.
2. Run Ruff and mypy.
3. Make sure no credentials, sessions, local output, or private content were added to Git.
4. Keep changes focused and document behavior changes when necessary.

---

## 📚 Documentation

More technical information is available in the [`docs/`](docs/) directory, including architecture notes, connector documentation, manifest details, and interface screenshots.

For repository navigation and code investigation, see [`MAPA.md`](MAPA.md).

---

## 📜 License

ALQuimista Studio is released under the **MIT License**. See [`LICENSE`](LICENSE) for details.

---

## ⚠️ Disclaimer

ALQuimista Studio is an independent open-source project and is **not officially affiliated with Atlassian, GitBook, Zendesk, Notion, Microsoft, Google, Obsidian, or any other platform mentioned in this repository**.

Platform names and trademarks belong to their respective owners.

---

<div align="center">

### 🧪 Transform knowledge. Keep it portable.

If ALQuimista is useful to you, consider giving the repository a ⭐.

</div>
