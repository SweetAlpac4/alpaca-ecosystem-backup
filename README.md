# Backup terminal Linux

Pilih aplikasi dan tampilan terminal yang ingin dipakai di laptop baru. Setiap modul bisa dipasang sendiri. Instalasi biasa berjalan luring setelah berkas modul selesai diunduh.

**[Kebutuhan per modul](REQUIREMENTS.md)** · [Contoh sesi Ghostty](terminal/pinfetch/) · [Panduan Catur](apps/catur/) · [Demo Kota](docs/kota.gif)

## Mulai di laptop baru

Siapkan Git dan Python sistem. Jalankan sebagai pengguna biasa dengan akun GitHub yang punya akses ke repo ini.

```sh
git clone https://github.com/SweetAlpac4/backup.git
cd backup
./restore.py --list
```

Misalnya, kalau yang kamu butuhkan hanya Catur dan pemutar video, cek pilihan lalu pasang keduanya.

```sh
./restore.py --only catur nonton --dry-run
./restore.py --only catur nonton
export PATH="$HOME/.local/bin:$PATH"
catur bot
```

Jika perintah belum dikenali di tab berikutnya, tambahkan baris `export PATH` tadi ke `~/.zshrc` atau `~/.bashrc`. Modul Pinfetch mengatur PATH untuk Zsh secara otomatis.

## Pilih modul

Klik nama modul untuk melihat cara pakai, tombol dan pengaturannya.

| Modul | Yang dipasang | Coba setelah instalasi |
|---|---|---|
| [catur](apps/catur/) | Chess TUI dengan perbaikan giliran, empat bot, tema dan replay | `catur bot acak` |
| [nonton](apps/nonton/) | Pemutar video mpv | `nonton ~/Videos` |
| [web](apps/web/) | Browser teks TextSurfer, Firefox opsional | `web --version` |
| [wa](apps/wa/) | WhatsApp lewat Send-rs dan pemilih emoji | `wa --mock` |
| [ghostty](terminal/ghostty/) | Konfigurasi Ghostty, tema Rosé Pine Moon dan pola latar | `latar status` |
| [pinfetch](terminal/pinfetch/) | Panel atas, info sistem, kalender GitHub dan startup Zsh | `pinfetch doctor` |
| [kota](terminal/kota/) | Animasi kota, otomatis saat diam di sesi Pinfetch | `kota demo` |
| [sonora](terminal/sonora/) | Pengendali musik Sonora, lirik dan spektrum | `spotify-panel` |
| [pintasan](terminal/pintasan/) | Pencarian pintasan dan bantuan F1 di Pinfetch | `pintasan catur` |

`terminal` adalah singkatan untuk lima modul dari Ghostty sampai Pintasan. Kamu bisa menambah modul kapan saja. Modul lain yang sudah terpasang tetap ada.

| Tujuan | Perintah |
|---|---|
| Hanya catur | `./restore.py --only catur` |
| Ghostty dan panel atas tanpa panel musik | `./restore.py --only ghostty pinfetch` |
| Seluruh tampilan terminal beserta Catur | `./restore.py --only terminal catur` |
| Semua modul | `./restore.py --all` |
| Uji di folder sementara | `./restore.py --all --home "$(mktemp -d)"` |

**Perubahan dari versi lama** — `./restore.py` tanpa argumen kini hanya menampilkan daftar. Gunakan `--all` untuk memulihkan semuanya. Opsi `--install-deps` mengizinkan akses jaringan untuk Web dan Nonton. Paket sistem dan aplikasi desktop perlu disiapkan terpisah.

## Unduh hanya folder yang dipilih

Untuk menghemat kuota, gunakan cara ini sebagai pengganti clone penuh. Contoh ini mengambil Web dan Kota tanpa paket Catur atau WhatsApp.

```sh
git clone --filter=blob:none --sparse https://github.com/SweetAlpac4/backup.git
cd backup
git sparse-checkout set apps/web terminal/kota
./restore.py --only web kota
```

Untuk menambah Catur nanti, jalankan `git sparse-checkout add apps/catur` lalu `./restore.py --only catur`. Gunakan `git sparse-checkout disable` untuk mengambil seluruh isi repo.

## Pembaruan dan data pribadi

Jalankan `git pull --ff-only` lalu ulangi `./restore.py --only` dengan nama modul yang ingin diperbarui. Pemasang menyimpan salinan berkas lama yang diganti di `~/.local/state/backup/before-restore-*/`. Hanya Pinfetch yang mengubah `.zshrc`. Ghostty mempertahankan pola latar pilihanmu. Catur mempertahankan konfigurasi, tema dan partai lokal.

Masuk ulang ke Sonora, Lichess dan GitHub jika dipakai. Tautkan ulang WhatsApp dari ponsel. Salin video, PGN dan partai tersimpan secara terpisah jika diperlukan. Jangan masukkan token, sesi, cache, lokasi cuaca, profil atau isi folder cadangan lokal ke Git.

Untuk menguji seluruh repo dari clone lengkap, jalankan `python3 -B -m unittest discover -s tests -v`. Pengujian menggunakan direktori sementara.
