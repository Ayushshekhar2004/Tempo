## Tempo 0.13 beta 1

Open a reviewed game and pause on a move. Choose **Move idea** to see what changed, **Compare** to explore Stockfish’s alternative or **Retry move** to try again with the answer hidden.

### New in this beta

- Explore development, tactics, pawn structure, king safety, strategy and endgames with board arrows and highlighted squares.
- Step through both continuations and see which threats or material changes follow. Check a different legal retry with Stockfish without changing the saved review.
- Optional Qwen coaching now uses evidence from the position and engine analysis. You can also select the experimental 8B model. Allow 15 GB of free space for its setup.

No terminal, Python, Node.js or separate Ollama installer is required.

### Choose one installer under Assets

| Computer | File | How to install |
| --- | --- | --- |
| Windows 11 x64 | **Tempo-Windows-x64.exe** | Run the installer and open Tempo Chess from Start. Requires Microsoft Edge WebView2. |
| Apple silicon Mac | **Tempo-macOS-arm64.pkg** | Open the package and launch Tempo in Applications. |
| Ubuntu 24.04 x64 desktop | **Tempo-Linux-amd64.deb** | Open with App Center, choose Install and launch Tempo Chess. |

Upgrading from 0.10, 0.11 or 0.12? Quit Tempo, back up your data and install the new version over it. Your profile, reviews and puzzles stay in the same local data folder. Portable and source installations use separate workspaces.

**Windows and Mac security warnings** may appear. The Windows executable and Mac installer lack publisher signatures. The Mac package is also unnotarized. Keep your security settings in place if installation is blocked. Intel Macs, ARM Windows and other Linux distributions are untested.

### Get started

1. Install Stockfish 19 from setup to analyze completed games and generate puzzles.
2. For AI explanations, choose **Set up Qwen3** in setup or Game History → Settings. Tempo recommends a model based on RAM, uses a private Ollama runtime by default, and shows download progress. Allow about 1.4–5.2 GB for the model, up to 1.8 GB for the runtime and extra disk space for installation. You can cancel setup or leave AI off.
3. Wait for the ready message and choose **Continue to profile** or **Save and return**. Automatic move explanations are optional.
4. Sync with your public Chess.com username, open a completed game and select a move. No Chess.com password is required.

### Optional verification

Each platform has a corresponding source ZIP. SHA256SUMS covers the installers and source archives. The release workflow signs the checksum file and the Ubuntu package with Sigstore. The .sigstore.json files are detached signatures for manual verification. Ubuntu App Center does not verify these bundles automatically.

With Cosign 3, download the Ubuntu installer and its matching signature into one folder and run

```sh
cosign verify-blob --bundle Tempo-Linux-amd64.deb.sigstore.json \
  --certificate-identity https://github.com/Ayushshekhar2004/Tempo/.github/workflows/check.yml@refs/tags/v0.13.0-beta.1 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com Tempo-Linux-amd64.deb
```

To verify the checksum file, substitute SHA256SUMS for Tempo-Linux-amd64.deb in both places. Compare your download’s SHA-256 with the verified file.

Tempo is independent of Chess.com. Use only for post-game review.
