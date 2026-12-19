# Alpaca Git & Alpaca Feed

[English](#english) · [Bahasa Indonesia](#bahasa-indonesia)

## English

Development takes place in the [private Alpaca Git repository](https://github.com/SweetAlpac4/alpaca-git). Alpaca Feed's history from `000af2c` and `7d25254` is preserved as `19207bc` and `c0f5f50`. This folder contains the restore integration. Existing module names and menu numbers still work.

| Alpaca Git | Alpaca Feed |
| --- | --- |
| ![Status and history in a test worktree](../../docs/previews/alpaca-git.png) | ![RSS and GitHub timeline with a preview pane](../../docs/previews/alpaca-feed.png) |

Install the [dependencies](../../REQUIREMENTS.md#alpaca-feed) and sign in with `gh` to an account that can read the private repository. Run these commands from the root of Alpaca Ecosystem Backup.

```sh
./restore.py --only alpaca-git --install-deps
./restore.py --only alpaca-feed --alpaca-git-rev main --install-deps
```

The first command uses the full SHA in `REVISION` in `install.py`. The second follows `main`. For reproducible results, use a trusted full SHA because the installer at the selected revision runs during installation. You can also set `ALPACA_GIT_REV`. The restore script fetches the revision into a temporary directory, then the installer builds with `Cargo.lock` and installs both commands in `~/.local/bin/`. The launcher uses the `gh` helper for GitHub credentials.

Without `--install-deps`, restore creates or updates the bootstrap launcher and keeps any existing executables. The launcher fetches the revision the first time you run it. To restore from a local checkout and a complete Cargo cache, use the following command.

```sh
ALPACA_GIT_SOURCE="$HOME/alpaca-git" CARGO_NET_OFFLINE=true ./restore.py --only alpaca-git --install-deps
```

Alpaca Feed keeps its existing XDG data and configuration paths. The workspace uses a separate `alpaca-git` directory. Copies of the previous commands are saved under `~/.local/state/backup/before-restore-alpaca-git-*/`. To update the pin, test the SHA with `--home` pointing to a temporary directory, then update `REVISION` in `install.py`.

## Bahasa Indonesia

Pengembangan ada di [repository privat Alpaca Git](https://github.com/SweetAlpac4/alpaca-git). Riwayat Feed dari 000af2c dan 7d25254 dipertahankan sebagai 19207bc dan c0f5f50. Folder ini hanya menyimpan integrasi restore. Nama modul lama dan nomor menu tetap berlaku.

| Alpaca Git | Alpaca Feed |
| --- | --- |
| ![Status dan riwayat di worktree uji](../../docs/previews/alpaca-git.png) | ![Timeline RSS dan GitHub dengan panel preview](../../docs/previews/alpaca-feed.png) |

Siapkan [dependensi](../../REQUIREMENTS.md#alpaca-feed) dan gunakan sesi gh yang dapat membaca repo privat. Jalankan dari akar Alpaca Ecosystem.

```sh
./restore.py --only alpaca-git --install-deps
./restore.py --only alpaca-feed --alpaca-git-rev main --install-deps
```

Perintah pertama memakai SHA lengkap di REVISION dalam install.py. Perintah kedua mengikuti main. Gunakan SHA lengkap tepercaya untuk hasil yang dapat diulang karena installer dari revisi tersebut akan dijalankan. Alternatifnya, tentukan ALPACA_GIT_REV. Revisi diambil ke direktori sementara, lalu installer membangun dengan Cargo.lock dan memasang kedua perintah di ~/.local/bin/. Akses GitHub memakai helper gh. Tidak ada token di peluncur.

Tanpa --install-deps, restore hanya membuat atau memperbarui peluncur bootstrap dan mempertahankan executable yang sudah ada. Peluncur mengambil revisi saat perintah pertama dibuka. Untuk restore dari clone lokal dan cache Cargo yang sudah lengkap gunakan perintah berikut.

```sh
ALPACA_GIT_SOURCE="$HOME/alpaca-git" CARGO_NET_OFFLINE=true ./restore.py --only alpaca-git --install-deps
```

Data dan konfigurasi XDG alpaca-feed tetap di tempat semula. Workspace memakai direktori alpaca-git terpisah. Salinan perintah lama tersimpan di ~/.local/state/backup/before-restore-alpaca-git-*/. Untuk memperbarui pin, uji SHA dengan --home pada direktori sementara lalu ubah REVISION di install.py.
