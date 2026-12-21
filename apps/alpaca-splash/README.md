# Alpaca Splash

[English](#english) · [Bahasa Indonesia](#bahasa-indonesia)

![Mayrell above green hills on the GNOME startup card](../../docs/previews/alpaca-splash.png)

## English

[Alpaca Splash](https://github.com/SweetAlpac4/alpaca-splash) is an optional GNOME Shell 50 extension that shows Mayrell while an app starts. Development takes place in the separate repository. This backup includes the restore installer and a preview. See the [animated preview](https://github.com/SweetAlpac4/alpaca-splash/blob/main/screenshots/mayrell.gif).

Check the [requirements](../../REQUIREMENTS.md#alpaca-splash) and run this from the root of Alpaca Ecosystem Backup as your desktop user.

```sh
./restore.py --only alpaca-splash --install-deps
```

Restore fetches the commit pinned in [install.py](install.py) into a temporary directory and runs its installer. To use another trusted commit, tag, or branch, pass `--alpaca-splash-rev REV` or set `ALPACA_SPLASH_REV`. Use a full commit SHA to reproduce an installation.

For offline restore, set `ALPACA_SPLASH_SOURCE` to the absolute path of a local Git checkout containing the selected revision. Back up `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-splash/config.json` separately. If you want to restore that file, set `ALPACA_SPLASH_CONFIG` to its saved path. The installer keeps your current configuration by default and saves a copy when you replace it.

```sh
ALPACA_SPLASH_SOURCE="$HOME/alpaca-splash" \
ALPACA_SPLASH_CONFIG="$HOME/my-backup/alpaca-splash.json" \
./restore.py --only alpaca-splash
```

Enable **Alpaca Splash** in Extensions or run the commands below from a GNOME session. If GNOME cannot find the extension, sign out and back in, then retry.

```sh
gnome-extensions enable alpaca-splash@alpaca.web.id
gnome-extensions info alpaca-splash@alpaca.web.id
```

For standalone installation and maintenance, see the [upstream guide](https://github.com/SweetAlpac4/alpaca-splash#english).

## Bahasa Indonesia

[Alpaca Splash](https://github.com/SweetAlpac4/alpaca-splash) adalah ekstensi opsional untuk GNOME Shell 50 yang menampilkan Mayrell saat aplikasi mulai dibuka. Pengembangannya ada di repo terpisah. Backup ini menyertakan pemasang untuk restore dan gambar pratinjau. Lihat [pratinjau animasi](https://github.com/SweetAlpac4/alpaca-splash/blob/main/screenshots/mayrell.gif).

Cek [kebutuhan sistem](../../REQUIREMENTS.md#alpaca-splash), lalu jalankan perintah ini dari folder utama Alpaca Ecosystem Backup dengan akun desktop kamu.

```sh
./restore.py --only alpaca-splash --install-deps
```

Restore mengambil commit yang dipatok di [install.py](install.py) ke direktori sementara dan menjalankan pemasangnya. Untuk memilih commit, tag, atau branch tepercaya lain, gunakan `--alpaca-splash-rev REV` atau set `ALPACA_SPLASH_REV`. Gunakan SHA commit lengkap agar instalasi bisa diulang dengan revisi yang sama.

Untuk restore luring, set `ALPACA_SPLASH_SOURCE` ke jalur absolut checkout Git lokal yang berisi revisi pilihan. Cadangkan `${XDG_CONFIG_HOME:-$HOME/.config}/alpaca-splash/config.json` secara terpisah. Jika ingin memulihkan berkas itu, set `ALPACA_SPLASH_CONFIG` ke jalur cadangannya. Pemasang mempertahankan pengaturan sekarang secara bawaan dan menyimpan salinan saat kamu menggantinya.

```sh
ALPACA_SPLASH_SOURCE="$HOME/alpaca-splash" \
ALPACA_SPLASH_CONFIG="$HOME/my-backup/alpaca-splash.json" \
./restore.py --only alpaca-splash
```

Aktifkan **Alpaca Splash** lewat aplikasi Extensions atau jalankan perintah berikut dari sesi GNOME. Jika GNOME belum menemukan ekstensinya, keluar dari sesi dan masuk kembali, lalu ulangi.

```sh
gnome-extensions enable alpaca-splash@alpaca.web.id
gnome-extensions info alpaca-splash@alpaca.web.id
```

Untuk instalasi langsung dan pemeliharaan, lihat [panduan di repo Alpaca Splash](https://github.com/SweetAlpac4/alpaca-splash#bahasa-indonesia).
