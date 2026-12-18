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

## Hibernasi adaptif

Tiga halaman lokal dengan port berbeda, satu aktif dan dua di latar. Profil Xvfb terpisah untuk tiap skenario. Versi uji membaca nilai RAM simulasi dari berkas dan mempercepat satu menit menjadi satu detik. Pemeriksaan dilakukan setiap detik. Nilai berikut berasal dari sampel terakhir tiap tahap, dengan PSS seluruh proses pada profil uji. Besarnya penghematan bergantung pada situs dan proses bersama.

| RAM tersedia | PSS awal (MiB) | PSS akhir (MiB) | Proses awal → akhir |
|---|---:|---:|---:|
| 28% | 364,62 | 365,31 | 10 → 10 |
| 16% | 356,67 | 273,35 | 10 → 8 |
| 9% | 363,57 | 275,26 | 10 → 8 |
| 9%, waktu bawaan nol | 364,90 | 365,58 | 10 → 10 |

Pada 9%, memilih kembali satu tab tidur menaikkan jumlah proses menjadi 9 dan PSS menjadi 337,83 MiB. Uji terpisah dengan keluaran audio virtual mempertahankan 11 proses selama audio diputar. Pada uji formulir, tab dengan ketikan tetap dimuat sementara tab latar lain dilepas. Biner distribusi memakai waktu sebenarnya dan membaca langsung dari Linux.

Pada uji biner distribusi dengan batas bawaan satu menit di profil sementara untuk pengujian, Ladybird melaporkan pelepasan dua tab. Kedua tab menampilkan bulan saat bilah diciutkan. Setelah salah satu dipilih, ikonnya kembali normal dan penanda tab lain tetap terlihat.

## ChatGPT web

Ladybird 2026.51.0, 17 Desember 2026. Halaman sintetis lewat `--resource-map` dan ekstensi pengujian, mode headless Qt offscreen. Panel gulir setinggi 200 piksel berisi 300 pesan dengan paragraf dan kode. Dalam pengujian awal, 297–298 isi pesan berada di luar layar dan tinggi panel yang dapat digulir tetap 33.300 piksel. [Uji regresi](../../tests/ladybird_chatgpt.js) memeriksa tinggi, identitas simpul, perpindahan atas–bawah–tengah–atas, tambahan 100 token, jeda, pembersihan saat ganti obrolan, blok berat dan pesan yang ditambahkan belakangan.

Dalam uji terpisah, setiap putaran menambahkan teks 100 kali ke paragraf terakhir dan membaca `scrollHeight` setelah setiap perubahan. Memakai `content-visibility: hidden` pada setiap giliran membuat uji ini lebih lambat. Versi akhir hanya menggunakannya untuk blok berat dalam giliran yang terlihat. Giliran lain menyembunyikan elemen anaknya dan mempertahankan ukuran kotak luar.

| Isi tiap pesan | Median aktif | Median dijeda |
|---|---:|---:|
| Satu paragraf dan satu blok kode pendek | 22,5 ms | 25 ms |
| Paragraf awal dan enam pasang kode serta paragraf | 23 ms | 24 ms |

Dua rangkaian aktif dan dua dijeda secara bergantian dalam dokumen yang sama, masing-masing enam putaran. Waktu tiap putaran dibulatkan ke milidetik sebelum menghitung median. Selisih kecil dan dapat berubah antarpercobaan. Uji ini tidak mengukur waktu muat, frame saat menggulir, penggunaan RAM atau kecepatan ChatGPT dengan akun. Pengukuran awal tinggi tiap pesan masih memerlukan layout.
