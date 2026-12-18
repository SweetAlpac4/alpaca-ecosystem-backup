# Restore Alpaca Git dan Alpaca Feed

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
