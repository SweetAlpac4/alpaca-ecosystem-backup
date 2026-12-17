# Ladybird dan Rosé Pine

Pengukuran 17 Desember 2026 pada Ladybird 2026.51.0. Dua profil uji terpisah di Xvfb 1536 × 920 dengan antarmuka gelap. Mode desktop asli mengikuti sistem. Sesi dijalankan bergantian. Ladybird memakai jalur rendering Qt di Xvfb, sehingga angka Wayland bisa berbeda.

| Uji | Tab baru | RSS (MiB) | PSS (MiB) | CPU (%) | Proses |
|---|---:|---:|---:|---:|---:|
| Bawaan | 1 | 518.4 | 345.6 | 0.24 | 6 |
| Rosé Pine | 1 | 563.4 | 371.3 | 0.24 | 8 |
| Bawaan | 3 | 721.3 | 446.2 | 0.57 | 8 |
| Rosé Pine | 3 | 608.9 | 396.8 | 0.38 | 8 |
| Bawaan | 5 | 923.2 | 542.4 | 0.19 | 10 |
| Rosé Pine | 5 | 641.4 | 413.5 | 0.38 | 8 |

Median total memori semua proses Ladybird per sampel dari smaps_rollup, setiap detik selama 5–6 detik. Interval pertama pada semua skenario dikeluarkan agar aktivitas awal tidak ikut dihitung. Pada satu tab Rosé Pine, CPU selama jendela lengkap mencapai 11,6% karena aktivitas pada detik pertama. RSS menjumlahkan kembali halaman bersama. PSS membagi halaman bersama di antara proses. CPU diestimasi dari selisih waktu proses selama 4–5 detik terakhir dengan 100% setara satu inti. Durasi singkat ini kurang cocok untuk membandingkan perubahan kecil CPU. Proses sesaat untuk mengirim HTML sudah berhenti ketika idle. Biaya memuat halaman dan CPU proses sesaat tidak tercakup.

Pada putaran terpisah dengan lima halaman HTTP sederhana di port berbeda, ambang pelepasan dipercepat ke satu menit. Empat perender latar berhenti. Sampel tepat sebelum dan sesudah pelepasan menunjukkan PSS sekitar 517 dan 356 MiB. PSS bertahan sekitar 356 MiB selama satu menit berikutnya. Pengaturan terpasang memakai 30 menit. Halaman yang dilepas dimuat ulang ketika dipilih.

Tab baru memakai alamat lokal http://127.0.0.1:27461/ agar Ladybird bisa berbagi perender tanpa mengubah kebijakan perOrigin. Soket systemd hanya mendengarkan loopback. Aset disertakan dalam HTML statis. Proses Python hanya berjalan saat diperlukan. Jam diperbarui per menit saat halaman terlihat.

Setelah Ladybird ditutup sepenuhnya, gunakan `ladybird-rose rollback` untuk memulihkan pengaturan dan menonaktifkan unit lokal. Gunakan `ladybird-rose apply` untuk memasang ulang. Perintah `ladybird-rose status` memeriksa pemantau tema dan soket. Cadangan awal ada di `original.json`.
