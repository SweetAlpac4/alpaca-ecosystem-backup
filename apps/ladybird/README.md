# Ladybird Rosé Pine

![Tab baru Ladybird dengan kucing Pinfetch dan kota di tepi teluk](preview.png)

Tab baru mengikuti tema Moon atau Mist dan motif Seigaiha, Kontur atau polos dari Ghostty. Tanpa konfigurasi Ghostty, halaman memakai Moon dan Seigaiha. Kota dan kucing berasal dari [Kota](../../terminal/kota/) dan [Pinfetch](../../terminal/pinfetch/). Semua gambar tersedia secara lokal.

## Pindah laptop

Pasang Ladybird dan buka sekali untuk membuat profil `default`. Tutup semua jendela Ladybird. Dari direktori utama repo, jalankan sebagai pengguna biasa.

```sh
./restore.py --only ladybird
~/.local/bin/ladybird-rose apply
~/.local/bin/ladybird-rose status
```

Gunakan `./restore.py --only ghostty ladybird` untuk membawa konfigurasi Ghostty juga. Lihat [kebutuhan sistem](../../REQUIREMENTS.md#ladybird).

Pemulihan hanya menyalin berkas tema, peluncur dan unit systemd. Perintah `apply` mengatur aksen Lavender, alamat tab baru, dan pelepasan tab latar setelah 30 menit. Tab yang dilepas dimuat ulang saat dipilih. Profil, riwayat dan akun browser tetap di laptop masing-masing.

Systemd menerima permintaan di `127.0.0.1:27461`. Setiap permintaan menjalankan proses singkat untuk mengirim halaman lokal. Ladybird bisa berbagi perender antartab baru. [Hasil pengujian RAM dan CPU](benchmark.md) mencakup satu, tiga dan lima tab.

## Kembali ke pengaturan awal

Tutup Ladybird dan jalankan `~/.local/bin/ladybird-rose rollback`. Perintah ini menonaktifkan unit tema dan mengembalikan tiga nilai dari `~/.local/state/ladybird-rose/original.json` selama nilainya masih sesuai dengan tema. Perubahan manual lain tetap tersimpan.
