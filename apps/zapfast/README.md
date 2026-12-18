# ZapFast Rosé Pine Moon

Palet mengikuti Ghostty Rosé Pine Moon, dengan panel ungu gelap, aksen Lavender, dan gelembung pesan keluar berwarna Plum. Wallpaper Kucing dan Kota memakai kucing Pinfetch, kota di tepi teluk, dan motif Seigaiha dari [tab baru Ladybird](../ladybird/). Palet dan wallpaper memakai pilihan Moon yang tetap.

![Kucing Pinfetch beristirahat di tepi kota pada malam hari](kucing-kota-moon.png)

## Pasang dan pulihkan

Pasang ZapFast dari [situs resmi](https://zapfast.rocks/download/). Versi yang diuji adalah [0.22.1](https://github.com/crmne/zapfast/releases/tag/v0.22.1). Keluar penuh dari aplikasi lewat menu tray atau `zapfast quit`, lalu jalankan dari akar repo.

```sh
./restore.py --only zapfast
```

Buka kembali ZapFast. Tema **Ghostty Rose Pine Moon** langsung dipilih dan juga tersedia di **Settings → Appearance**. Restore memasang wallpaper Kucing dan Kota untuk akun aktif yang sudah memiliki pengaturan lokal. Untuk akun baru atau akun lain, pilih **Wallpaper → Choose image** di pengaturan dan buka `~/.config/zapfast/wallpapers/kucing-kota-moon.png`. Sesuaikan jalurnya jika memakai `XDG_CONFIG_HOME`.

Installer mengubah pilihan tema dan wallpaper akun aktif saja. Berkas pengaturan lama yang ditimpa disalin ke `~/.local/state/backup/before-restore-zapfast-*/`. Repo menyimpan palet dan wallpaper lokal serta pemulih tema. Data sesi dan percakapan ada di instalasi ZapFast masing-masing.

## Kembali ke tampilan sebelumnya

Pilih tema sebelumnya di **Settings → Appearance**. Di pengaturan wallpaper, hapus gambar Kucing dan Kota atau pilih gambar lain.
