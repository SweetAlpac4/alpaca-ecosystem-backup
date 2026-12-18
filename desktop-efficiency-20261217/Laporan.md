# Hasil optimasi desktop · 17 Desember 2026

Semua tabel perbandingan memakai urutan **sebelum → sesudah**. Pengukuran dilakukan di Ubuntu dengan akun dan konfigurasi lokal. Angka di bawah memakai titik desimal.

## Pinfetch dan Sonora

Cakupan tabel ini mencakup shell, tmux, Pinfetch, Sonora, daemon bersama, dan proses pendukung terminal. Angka untuk Ghostty beserta seluruh proses tersebut ada di tabel berikutnya.

| Uji | RSS (MiB) | PSS (MiB) | CPU (%) | Proses |
|---|---:|---:|---:|---:|
| 1 · idle | 138.75 → 130.79 | 53.52 → 53.93 | 1.98 → 0.68 | 12 → 12 |
| 1 · kota demo | 164.54 → 156.51 | 67.42 → 67.91 | 6.60 → 5.51 | 13 → 13 |
| 3 · idle | 406.97 → 328.17 | 160.94 → 123.61 | 2.31 → 2.28 | 36 → 34 |
| 3 · kota demo | 483.94 → 405.53 | 201.85 → 164.82 | 16.73 → 16.34 | 39 → 37 |
| 5 · idle | 678.51 → 524.59 | 265.04 → 192.19 | 6.61 → 3.73 | 60 → 56 |
| 5 · kota demo | 807.06 → 653.47 | 333.03 → 260.25 | 31.70 → 25.89 | 65 → 61 |

Pada lima terminal idle, PSS turun 72.85 MiB (27.5%) dan CPU turun 2.88 poin persentase. Pada satu terminal idle, biaya daemon membuat PSS naik 0.41 MiB. Dengan lima animasi aktif, PSS turun 72.78 MiB dan CPU turun 5.81 poin persentase.

### Total termasuk Ghostty

| Uji | RSS (MiB) | PSS (MiB) | CPU (%) | Proses |
|---|---:|---:|---:|---:|
| 1 · idle | 430.52 → 428.19 | 267.89 → 288.02 | 160.50 → 285.46 | 13 → 13 |
| 1 · kota demo | 459.45 → 454.14 | 286.02 → 302.11 | 142.45 → 292.93 | 14 → 14 |
| 3 · idle | 1303.32 → 1210.52 | 765.66 → 724.08 | 320.53 → 343.51 | 39 → 37 |
| 3 · kota demo | 1376.69 → 1296.51 | 800.88 → 775.52 | 297.76 → 317.65 | 42 → 40 |
| 5 · idle | 2177.74 → 2025.02 | 1238.42 → 1177.31 | 268.62 → 327.13 | 65 → 61 |
| 5 · kota demo | 2302.53 → 2143.88 | 1309.64 → 1235.36 | 290.81 → 329.87 | 70 → 66 |

Ghostty memakai OpenGL perangkat lunak di Xvfb. CPU total naik pada semua ukuran uji. Contohnya, saat lima terminal idle, angka total naik dari 268.62% ke 327.13%. Angka CPU di sini mencakup rendering lima proses Ghostty independen dengan shader, GIF, dan animasi. Hasil ini spesifik untuk display uji.

### Penutupan dan stabilitas

| Jumlah jendela | Proses tersisa sebelum | Proses tersisa sesudah |
|---:|---:|---:|
| 1 | 9 | 0 |
| 3 | 27 | 0 |
| 5 | 47 | 0 |

Jendela ditutup bergiliran dengan SIGTERM ke masing-masing Ghostty saat kota aktif. Sesudah penutupan terakhir, jeda observasi sekitar 3.6 detik. Pada versi baru, jumlah panel turun 5 → 4 → 3 → 2 → 1 → 0. Pemeriksaan PID akhir melalui /proc juga mencakup zombie. Semua PID yang dicatat sebelum penutupan hilang. Sisa sesi baseline dibersihkan sesudah pencatatan.

Uji tambahan memakai lima pseudo-terminal Zsh dan tmux selama 45 detik idle lalu 45 detik dengan lima animasi kota. Setelah SIGHUP bertahap, semua PID yang dilacak hilang. Satuan tabel berikut adalah MiB PSS. Kolom awal dan akhir memakai median lima sampel.

| Fase | Minimum | Median | Maksimum | Awal | Akhir |
|---|---:|---:|---:|---:|---:|
| idle | 191.04 | 191.54 | 203.37 | 191.66 | 192.08 |
| active | 260.30 | 261.36 | 261.51 | 260.46 | 261.49 |

### Perubahan dan uji fungsi

- Satu daemon per direktori runtime pengguna mengelola D-Bus MPRIS, lirik, kontrol, pencarian dan pembacaan PipeWire. Panel berlangganan melalui Unix socket privat. Kunci eksklusif sepanjang umur daemon melindungi startup bersamaan. Daemon menunggu 1.2 detik ketika pelanggan terakhir pergi, membatalkan pekerjaan, menunggu anak proses dan melepas socket.
- Lima klien pada pemutar MPRIS simulasi menerima perubahan status dalam 35 ms. Dua panggilan GetAll mencakup koneksi awal dan satu perubahan. Penyegaran cadangan berjalan tiap 2 detik saat memutar dan 5 detik saat berhenti. Uji sepuluh klien bersamaan, SIGTERM, pemulihan socket setelah SIGKILL, pembatalan pencarian, pemilihan lagu dan lirik bersama lulus.
- Pembacaan audio dan FFT dibagi antarpanel. Semua 120 perbandingan spektrum dengan implementasi lama cocok pada 40 blok audio sintetis dan tiga lebar. Sesi Sonora Flatpak dengan pemutaran audio langsung belum diuji.
- Launcher Pinfetch beralih ke tmux dengan exec. Opsi exit-unattached berlaku pada server privat setiap terminal. Formatter Rosé berjalan di proses panel, mengikuti perubahan tema dan konfigurasi. Keluaran ANSI sama di 60, 95, 122, 154, dan 191 kolom. Tiga sesi lama tanpa klien yang hanya berisi dashboard dan kota idle dibersihkan. Dua sesi aktif mendapat aturan penutupan dan panel Sonora baru. Launcher lama berakhir bersama sesi masing-masing.

## RAMtop

| Uji | RSS (MiB) | PSS (MiB) | CPU (%) | Proses |
|---|---:|---:|---:|---:|
| Wayland · idle | 140.70 → 115.99 | 81.29 → 64.88 | 0.00 → 0.00 | 1 → 1 |
| Xvfb · GTK bawaan · idle | 196.41 → 171.05 | 118.77 → 101.39 | 0.00 → 0.00 | 1 → 1 |
| Xvfb · GTK bawaan · aktif | 198.23 → 172.78 | 114.91 → 102.95 | 14.57 → 17.82 | 1 → 1 |
| Xvfb · Cairo · idle | 137.78 → 44.95 | 58.41 → 14.50 | 0.00 → 0.00 | 1 → 1 |
| Xvfb · Cairo · aktif | 139.41 → 46.52 | 59.60 → 15.63 | 10.57 → 11.35 | 1 → 1 |

Pada desktop Wayland saat ini PSS idle turun 20.2%. **Target 30 MiB tercapai pada Cairo di Xvfb.** Renderer bawaan GTK dipertahankan karena memaksa Cairo mengubah rasterisasi teks dan tombol pada 2,609 piksel layar utama. Pada renderer bawaan Xvfb, CPU saat membuka dan membatalkan dialog berulang kali naik 3.25 poin persentase. CPU idle terukur 0%. Rentang PSS Rust saat uji aktif sebesar 102.95–102.97 MiB pada renderer bawaan dan 15.63–15.63 MiB pada Cairo.

- Kode Rust menggunakan pustaka standar dan ABI GTK4, Gio, GLib, GObject serta Cairo yang tersedia di Ubuntu. Ukuran executable 385,792 byte. Build menggunakan rustc 1.93.1 dari paket Ubuntu yang diekstrak sementara. Untuk membangun ulang dengan rustc terpasang, jalankan `~/.local/src/ramtop/build.sh`. Hasil build berada di direktori sumber.
- RAMtop membaca snapshot saat pembukaan dan setelah penghentian proses, sesuai perilaku Python. Lima baris GTK dipakai ulang. Cache Cairo menyimpan bingkai, kucing dan pita sesuai ukuran. Warna tombol mengikuti CSS. Statistik diambil dari /proc dengan pengelompokan aplikasi dan pemeriksaan UID, waktu mulai serta pidfd.
- Uji mencakup satu instance, klik pita, Escape, Batal, konfirmasi, SIGTERM pada proses sleep khusus, penyegaran dan notifikasi setelah 900 ms. PID 1, proses sendiri, proses terlarang dan waktu mulai yang berubah dilewati. Uji akhir memakai perintah ramtop dari PATH. Python asli tersimpan di direktori laporan.

## Perbandingan visual

Data tetap menyamakan penggunaan RAM, daftar proses, waktu atau seed yang relevan. Implementasi pembacaan statistik di kedua RAMtop diganti data uji hanya pada salinan khusus perbandingan visual.

| Tampilan | Sebelum | Sesudah | Piksel berbeda |
|---|---|---|---:|
| RAMtop terang | [Python](orig-default-main.png) | [Rust](rust-auto-ref-main.png) | 0 |
| Dialog terang | [Python](orig-default-prompt.png) | [Rust](rust-auto-ref-prompt.png) | 0 |
| RAMtop gelap | [Python](orig-default-dark-main.png) | [Rust](rust-auto-ref-dark-main.png) | 0 |
| Dialog gelap | [Python](orig-default-dark-prompt.png) | [Rust](rust-auto-ref-dark-prompt.png) | 0 |
| Sonora offline, frame tetap | [Awal](before-panel.png) | [Akhir](after-panel.png) | 0 |
| Rosé dan kota dengan waktu serta seed tetap | [Awal](before-fixed.png) | [Akhir](final-fixed.png) | 0 |

Keempat pasang tangkapan RAMtop juga identik jika kedua versi memakai Cairo. Untuk uji Rosé, formatter lama diambil dari cadangan dan formatter baru dari instalasi. Keduanya memakai kode kota asli. Tangkapan langsung [terminal awal](before-terminal.png) dan [terminal akhir](final-terminal.png) berbeda pada 80,925 piksel. [Kota awal](before-city.png) dan [kota akhir](final-city.png) berbeda pada 571,521 piksel. Jam, statistik, GIF, karakter bergerak dan seed kota pada pengambilan langsung bervariasi. Perbandingan terkontrol mencakup frame yang diuji.

## Metode

- Ghostty nyata dengan Zsh dan tmux, konfigurasi lokal, ukuran 132 × 43, 1/3/5 jendela terpisah secara bersamaan, Xvfb 1440 × 1000 dan D-Bus terisolasi. Sonora offline. Pemanasan 6 detik untuk satu jendela dan 14 detik untuk tiga atau lima jendela. Tiap fase diamati sekitar 8–9 detik dengan interval sekitar satu detik. Fase aktif menjalankan `kota demo` di setiap terminal.
- RSS dan PSS berasal dari smaps_rollup. Angka memori dan proses memakai median jumlah per sampel. RSS menghitung ulang halaman bersama. CPU memakai selisih tick pengguna dan sistem termasuk anak yang telah dipanen, untuk PID yang ada pada awal dan akhir interval. 100% setara satu inti. Proses sangat singkat dapat luput. Sampel mentah ada pada berkas JSON dengan urutan PID, nama, RSS KiB, PSS KiB, tick kumulatif. Gunakan awalan `before` dan `final` untuk dua tabel terminal. Awalan `after` menyimpan pengukuran antara sebelum integrasi formatter Rosé.
- RAMtop pada Wayland memakai tujuh sampel idle berjarak 450 ms. Xvfb memakai sekitar 12 detik idle dan 11 detik aktif dengan 42 siklus klik dan Escape. Satu pengukuran per kondisi. Hasil CPU peka terhadap beban mesin dan renderer. Uji stabilitas mencakup interval yang dicatat.

## Rollback

Jalankan `~/backup/desktop-efficiency-20261217/rollback` untuk mengembalikan seluruh titik masuk dan modul lama. Argumen `ramtop` atau `panel` membatasi pemulihan. Buka ulang aplikasi dan terminal untuk memuat versi yang dipulihkan. Modul IPC tambahan menjadi tidak aktif setelah panel versi baru terakhir ditutup. Skrip diuji di direktori terisolasi dan setiap berkas hasil pemulihan dibandingkan dengan cadangannya.
