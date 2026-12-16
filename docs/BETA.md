## Tempo 0.12 beta 1

Set up optional AI coaching inside Tempo. No terminal, Python, Node.js or separate Ollama installer is required.

### Security changes

- Each launch creates a fresh local API session. Open Tempo from the app or launcher. Bookmarked server addresses will no longer work on their own.
- Mac and Linux builds restrict access to local game data to your user account. The database and backups remain unencrypted.
- Tempo limits archive and engine downloads. It no longer searches the system PATH for Stockfish.
- If you previously relied on standalone Ollama, open Settings and choose **Set up Qwen3** to install a private copy. To keep a trusted external service instead, set `TEMPO_EXTERNAL_OLLAMA=1` before launch on a system without a private copy.

### Choose one installer under Assets

| Computer | File | How to install |
| --- | --- | --- |
| Windows 11 x64 | **Tempo-Windows-x64.exe** | Run the installer and open Tempo Chess from Start. Requires Microsoft Edge WebView2. |
| Apple silicon Mac | **Tempo-macOS-arm64.pkg** | Open the package and launch Tempo in Applications. |
| Ubuntu 24.04 x64 desktop | **Tempo-Linux-amd64.deb** | Open with App Center, choose Install and launch Tempo Chess. |

Upgrading from 0.10 or 0.11? Quit Tempo, back up your data and install the new version over it. Your profile, reviews and puzzles stay in the same local data folder. Portable and source installations use separate workspaces.

**Windows and Mac security warnings** may appear. The Windows executable and Mac installer lack publisher signatures. The Mac package is also unnotarized. Keep your security settings in place if installation is blocked. Intel Macs, ARM Windows and other Linux distributions are untested.

### Get started

1. Install Stockfish 19 from setup to analyze completed games and generate puzzles.
2. For AI explanations, choose **Set up Qwen3** in setup or Game History → Settings. Tempo recommends a model based on RAM, uses a private Ollama runtime by default, and shows download progress. Allow about 1.4–4.5 GB of downloads and extra disk space for installation. You can cancel setup or leave AI off.
3. Wait for the ready message and choose **Continue to profile** or **Save and return**. Automatic move explanations are optional.
4. Sync with your public Chess.com username, open a completed game and select a move. No Chess.com password is required.

### Optional verification

Each platform has a corresponding source ZIP. SHA256SUMS covers the installers and source archives. The release workflow signs the checksum file and the Ubuntu package with Sigstore. The .sigstore.json files are detached signatures for manual verification. Ubuntu App Center does not verify these bundles automatically.

With Cosign 3, download the Ubuntu installer and its matching signature into one folder and run

```sh
cosign verify-blob --bundle Tempo-Linux-amd64.deb.sigstore.json \
  --certificate-identity https://github.com/Ayushshekhar2004/Tempo/.github/workflows/check.yml@refs/tags/v0.12.0-beta.1 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com Tempo-Linux-amd64.deb
```

To verify the checksum file, substitute SHA256SUMS for Tempo-Linux-amd64.deb in both places. Compare your download’s SHA-256 with the verified file.

Tempo is independent of Chess.com. Use only for post-game review.
