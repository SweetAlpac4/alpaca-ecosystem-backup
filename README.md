# Backup terminal Linux

Pulihkan terminal dan aplikasi di laptop baru dengan memilih dari **10 modul**. Setiap modul bisa dipasang sendiri atau ditambahkan belakangan. Modul yang dilewati tetap seperti semula, termasuk jika sudah terpasang.

[Persiapan per modul](REQUIREMENTS.md) · [Contoh sesi Ghostty](terminal/pinfetch/) · [Panduan Mayrell Codex](apps/mayrell/) · [Demo Kota](docs/kota.gif)

## Pindah laptop

Siapkan Git dan Python 3.11+ di Linux. Jalankan sebagai pengguna biasa dengan akses ke repo ini. Untuk paket biner, cek [arsitektur dan versi pustaka yang dibutuhkan](REQUIREMENTS.md) sebelum pindah.

```sh
git clone https://github.com/SweetAlpac4/backup.git
cd backup
./restore.py --pick
```

1. Ketik nomor atau nama modul, misalnya `1 2 3 4 5 7` atau `terminal mayrell`. Keduanya memilih lima modul terminal dan kit Mayrell untuk Codex.
2. Periksa folder tujuan dan daftar yang akan dipasang. Menu juga mencetak perintah yang bisa disimpan untuk laptop berikutnya.
3. Ketik `y` untuk memasang pilihan. Tekan Enter tanpa mengetik apa pun untuk batal.

Di terminal interaktif, `./restore.py` langsung membuka menu. Gunakan `./restore.py --list` untuk melihat daftar saja. Tambahkan `--dry-run` untuk melihat rencana tanpa menulis berkas.

Setelah pemasangan, buka tab baru. Jika perintah belum dikenali, jalankan `export PATH="$HOME/.local/bin:$PATH"` dan tambahkan baris itu ke `~/.zshrc` atau `~/.bashrc`. Pinfetch sudah mengaturnya untuk Zsh.

## Pilih yang ingin dibawa

| No. | Modul | Isi | Coba setelah pemasangan |
|---|---|---|---|
| 1 | [ghostty](terminal/ghostty/) | Tema Rosé Pine Moon, konfigurasi Ghostty dan pola latar | `latar status` |
| 2 | [pinfetch](terminal/pinfetch/) | Panel atas dengan si belang, info sistem, kalender GitHub, tmux dan startup Zsh | `pinfetch doctor` |
| 3 | [kota](terminal/kota/) | Animasi kota dan cuaca opsional | `kota demo` |
| 4 | [sonora](terminal/sonora/) | Panel musik, si oren, lirik dan spektrum | `spotify-panel` |
| 5 | [pintasan](terminal/pintasan/) | Pencarian pintasan dan bantuan F1 | `pintasan catur` |
| 6 | [catur](apps/catur/) | Chess TUI, empat bot luring, tema dan replay | `catur bot acak` |
| 7 | [mayrell](apps/mayrell/) | Patch tampilan, tema dan maskot untuk TUI Codex CLI 0.177.4 | `codex` setelah [aktivasi](apps/mayrell/#bangun-dan-aktifkan) |
| 8 | [nonton](apps/nonton/) | Pemutar video mpv | `nonton ~/Videos` |
| 9 | [web](apps/web/) | Browser teks TextSurfer dan opsi Firefox | `web --version` |
| 10 | [wa](apps/wa/) | WhatsApp lewat Send-rs dan pemilih emoji | `wa --mock` |

Grup `terminal` berisi modul 1–5. Grup `apps` berisi modul 6–10.

**Integrasi opsional.** Kota, Sonora, dan Pintasan punya perintah sendiri. Tambahkan Pinfetch untuk membuat Kota muncul saat shell diam, menampilkan sampul dan panel musik otomatis, serta membuka bantuan dengan F1. Pinfetch bisa memakai tema Ghostty yang sudah ada.

**Mayrell Codex.** Installer menyalin kit ke `~/.local/share/codex-mayrell/` dan membiarkan instalasi Codex saat ini tetap berjalan. Ikuti [panduan kompilasi dan aktivasi](apps/mayrell/#bangun-dan-aktifkan) untuk memakai tampilannya.

## Pasang langsung lewat perintah

| Tujuan | Perintah |
|---|---|
| Pratinjau pilihan | `./restore.py --only pinfetch kota --dry-run` |
| Hanya panel atas | `./restore.py --only pinfetch` |
| Hanya Catur dan pemutar video | `./restore.py --only catur nonton` |
| Terminal lengkap dengan Mayrell | `./restore.py --only terminal mayrell` |
| Seluruh tampilan terminal kecuali panel musik | `./restore.py --only terminal --exclude sonora` |
| Aplikasi saja | `./restore.py --only apps` |
| Semua kecuali WhatsApp dan Web | `./restore.py --all --exclude wa web` |
| Seluruh modul | `./restore.py --all` |
| Simulasi ke folder kosong | `./restore.py --all --home "$(mktemp -d)"` |

Perintah `--only` dan `--all` langsung memasang pilihan. Restore standar berjalan luring setelah berkas modul diunduh. Opsi `--install-deps` mengizinkan Web dan Nonton mengunduh dependensi. Siapkan paket sistem dan aplikasi desktop secara terpisah.

## Unduh sebagian repo

Untuk menghemat kuota, gunakan cara ini sebagai pengganti clone penuh. Contoh ini mengambil Web dan Kota saja.

```sh
git clone --filter=blob:none --sparse https://github.com/SweetAlpac4/backup.git
cd backup
git sparse-checkout set apps/web terminal/kota
./restore.py --only web kota
```

Untuk menambah Catur, jalankan `git sparse-checkout add apps/catur` lalu `./restore.py --only catur`. Menu menandai modul yang belum diunduh. Gunakan `git sparse-checkout disable` untuk mengambil semuanya.

## Perbarui tanpa kehilangan pengaturan

Jalankan `git pull --ff-only` lalu ulangi `./restore.py --pick` atau `./restore.py --only` dengan nama modul yang ingin diperbarui. Installer menyimpan salinan berkas lama yang diganti di `~/.local/state/backup/before-restore-*/`.

- Hanya Pinfetch yang menambahkan blok startup ke `.zshrc`. Pengaturan pengguna di `~/.config/pinfetch/config` dan `boxes.conf` dipertahankan saat memperbarui.
- Ghostty mempertahankan pilihan latar. Catur mempertahankan konfigurasi, tema dan partai lokal. WhatsApp mempertahankan profil lokal.
- Setelah pindah laptop, masuk ulang ke layanan yang dipakai, termasuk GitHub, Codex, Sonora dan Lichess. Tautkan ulang WhatsApp dari ponsel. Salin video, PGN dan partai tersimpan secara terpisah bila perlu.
- Simpan token, sesi, cache, lokasi cuaca, profil dan cadangan lokal di luar Git.

Untuk menguji instalasi dari clone lengkap, jalankan `python3 -B -m unittest discover -s tests -v`. Pengujian memakai direktori sementara.
