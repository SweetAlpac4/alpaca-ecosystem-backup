# Baseline rendering alpaca.web.id

Pengukuran 18 Desember 2026 pada Ubuntu 26.04.1 LTS, Intel N100 (4 CPU logis), Intel UHD Alder Lake-N (8086:46d1, i915), Mesa 26.0.8, RAM 7,0 GiB dan swap 4,0 GiB. Sekitar 4 GiB RAM tersedia sebelum investigasi dan sekitar 2,4 GiB selama pengujian. Paket Ladybird 2026.51.1 menggunakan tag upstream `e73588885f7352287e4211c1596f8a8283cd9472`. Customisasi Alpaca ada di monorepo `main`, HEAD awal `670ef79`. Benchmark menggunakan biner langsung supaya kondisi awal terisolasi dari konfigurasi, tema, plugin Qt, dan ekstensi pengguna. [Rilis resmi](https://github.com/LadybirdBrowser/ladybird/releases/tag/2026.51.1).

## Metode

Browser berjalan bergantian di desktop, DPR 1,25, dengan profil kosong dan sandbox aktif. Driver membuka `about:blank`, membuka tab situs publik, menunggu tombol masuk aktif, mengunjungi lima biome, membuka Personal Room dan Fishing lewat laptop di dalam ruangan, kembali ke portofolio, menutup tab situs, lalu mengukur kembali di tab kosong. Navigasi antardunia menggunakan `scrollTo({behavior: 'smooth'})` sebagaimana jalur hotbar. Rekaman rAF berisi 60 interval dan mencakup bagian transisi serta waktu sesudahnya.

Setiap fase memori menggunakan lima pembacaan `/proc/<pid>/smaps_rollup` sekitar satu detik terpisah. PSS adalah metrik utama. RSS total menghitung halaman bersama lebih dari sekali. USS menjumlahkan `Private_Clean` dan `Private_Dirty`. Kolom peak adalah maksimum sampel PSS di fase itu. CPU dihitung dari delta waktu proses yang ada di kedua ujung interval. Proses singkat yang keluar di antara sampel dapat terlewat. 100% setara satu inti. Pohon mencakup driver dan turunannya. Catatan per proses menyertakan descriptor DRM yang dapat dibaca dan PSS pada akhir setiap fase.

## Hasil awal

| Fase | RSS Ladybird (MiB) | PSS Ladybird (MiB) | USS Ladybird (MiB) | Peak PSS (MiB) | CPU Ladybird | PSS Firefox (MiB) | CPU Firefox |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tab kosong awal | 395,62 | 234,12 | 140,03 | 234,12 | 2,34% | 668,55 | 40,18% |
| Setelah masuk Overworld | 712,41 | 500,39 | 397,26 | 504,20 | 36,80% | 661,98 | 54,78% |
| Personal Room siap | 1066,83 | 830,92 | 707,54 | 859,45 | 30,05% | 928,69 | 102,00% |
| WorldCanvas Fishing | 1100,94 | 864,64 | 740,92 | 866,95 | 61,99% | 902,79 | 74,43% |
| Setelah Start Fishing | 932,14 | 695,01 | 570,56 | 696,30 | 60,73% | 856,41 | 65,69% |
| Portofolio setelah keluar dari Room | 922,84 | 685,71 | 561,26 | 694,66 | 31,28% | 858,66 | 35,86% |
| Tab ditutup, 1–5 detik | 886,91 | 662,79 | 551,36 | 662,79 | 1,36% | 653,53 | 2,27% |

Ladybird putaran pertama membuka tombol masuk dalam 2,04 s (navigation load 1,26 s). Firefox 2,28 s (navigation load 1,41 s). Viewport aktual Ladybird 1273 × 728 dan Firefox 1228 × 672. Firefox masih menjalankan pekerjaan startup pada sampel tab kosong. Angka Firefox mendampingi pemeriksaan perilaku dan visual. Perbandingan performa yang presisi memerlukan viewport, startup settle, dan kondisi sistem yang disamakan.

| Tujuan gulir | rAF median Ladybird | rAF p95 Ladybird | rAF median Firefox | rAF p95 Firefox |
|---|---:|---:|---:|---:|
| Cave | 16,7 ms | 34,6 ms | 18 ms | 50 ms |
| Deep Dark | 16,7 ms | 33,3 ms | 18 ms | 56 ms |
| Nether | 16,7 ms | 33,4 ms | 18 ms | 51 ms |
| End | 16,7 ms | 33,3 ms | 18 ms | 54 ms |

rAF mengukur frekuensi callback dokumen. Presentasi frame dan rincian waktu layout, painting, compositing, JS, maupun utilisasi GPU belum diukur. Pengujian sesudah perubahan engine belum tersedia karena belum ada patch tervalidasi.

## Reproduksi

Jalankan dari `apps/ladybird` dengan akses jaringan, desktop, dan listener loopback. Pilih direktori keluaran yang belum ada. Jalankan satu browser per putaran.

```sh
python3 -B benchmark-rendering.py ladybird ~/.local/opt/ladybird-2026.51.1/bin/ladybird-driver /tmp/alpaca-render-ladybird --windowed --secondary
python3 -B benchmark-rendering.py firefox /snap/bin/geckodriver /tmp/alpaca-render-firefox --windowed
```

Sesi awal menghasilkan screenshot dan log di `/tmp/alpaca-render-lb1` dan `/tmp/alpaca-render-ff1`. Screenshot publik diambil tanpa login. Reproduksi membutuhkan deployment situs yang sebanding. Deployment ini memuat `/assets/index-DOFdShIu.js` dan `/assets/index-BLLifVA8.css`. Nama berkas tersebut cocok dengan `dist/` dari checkout referensi lokal.

## Pengulangan 2026.51.1 dan lokalisasi proses

Putaran kedua memakai viewport 1193 × 817, DPR 1,25. Tombol masuk aktif pada 2,10 s. Median rAF tetap 16,7 ms dengan p95 33,3–33,4 ms di empat transisi. Angka puncak teramati dalam putaran ini adalah 934,49 MiB PSS di Personal Room. Perbedaan viewport dan status startup membatasi perbandingan angka antarputaran.

| Fase | RSS (MiB) | PSS (MiB) | USS (MiB) | Peak PSS (MiB) | CPU | GPU process PSS akhir (MiB) | Render process PSS akhir (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tab kosong | 381,97 | 224,31 | 134,07 | 224,38 | 3,14% | 59,48 | 27,11 |
| Overworld | 705,81 | 493,86 | 391,06 | 497,58 | 31,46% | 161,39 | 93,06 |
| Personal Room | 1169,61 | 933,94 | 811,00 | 934,49 | 29,68% | 270,41 | 414,13 |
| WorldCanvas Fishing | 990,01 | 753,99 | 630,71 | 756,41 | 55,32% | 289,88 | 207,85 |
| Setelah Start Fishing | 988,11 | 751,48 | 627,75 | 752,94 | 58,36% | 289,91 | 212,65 |
| Kembali ke End | 978,77 | 742,14 | 618,41 | 742,79 | 29,71% | 289,96 | 202,01 |
| Tab ditutup, sekitar 1–5 detik | 949,21 | 725,31 | 614,31 | 725,32 | 1,75% | 282,00 | 189,33 |
| Tab ditutup, sekitar 31–35 detik | 857,66 | 640,03 | 529,12 | 640,03 | 0,19% | 282,03 | 119,81 |

PSS pada sampel 31–35 detik adalah 415,72 MiB di atas tab kosong awal. PID GPU dan render tetap sama dengan baseline. Kenaikan PSS proses GPU pada akhir fase sekitar 222,55 MiB, dan proses render sekitar 92,70 MiB. Ini menunjukkan letak sebagian besar retensi dalam memori proses Linux. PSS proses GPU tidak mengukur total memori device atau jumlah framebuffer hidup. Renderer WebGL kedua dilaporkan sebagai `ANGLE (Intel, Mesa Intel(R) Graphics (ADL-N), OpenGL ES 3.2)`. Proses UI dan GPU membuka `/dev/dri/renderD128`. Hasil ini menunjukkan WebGL berakselerasi pada GPU Intel. Angka dan screenshot ada di `/tmp/alpaca-render-lb2.jsonl` dan `/tmp/alpaca-render-lb2/`.

## Perbandingan paket 2026.51.0

Paket sistem `/opt/ladybird` menjalankan alur yang sama dengan viewport 1273 × 728. Tombol masuk aktif pada 2,74 s, Room mencapai `ready`, dan rAF ke empat biome memiliki median 16,7 ms dan p95 33,3–33,4 ms. PSS awal 272,99 MiB, 876,85 MiB ketika Room siap, 734,88 MiB pada 1–5 detik setelah tutup tab, dan 604,01 MiB sekitar 31–35 detik setelah tutup tab. CPU terakhir 0,19%. Retensi juga terlihat di versi sebelumnya. Sampel tunggal dan perbedaan viewport di pengulangan 2026.51.1 membatasi kesimpulan tentang perubahan kecil antarrilis. Catatan rilis 2026.51.1 menyebut perbaikan tab saat pembaruan paket dan beberapa crash, tanpa menyebut temuan retensi ini. [Catatan rilis](https://github.com/LadybirdBrowser/ladybird/releases/tag/2026.51.1).

## Kontrol tanpa Personal Room

```sh
python3 -B benchmark-rendering.py ladybird ~/.local/opt/ladybird-2026.51.1/bin/ladybird-driver /tmp/alpaca-render-no-room --windowed --skip-room
```

Pada viewport 1273 × 728, kontrol menggulir ke empat biome tanpa membuka Room atau membuat konteks WebGL dari probe. Tab kosong mulai pada 225,83 MiB PSS. Sebelum tutup tab, PSS 606,77 MiB dan CPU 32,60%. Pada 1–5 detik setelah tab ditutup, PSS 558,25 MiB. Pada 31–35 detik, RSS 674,44 MiB, PSS 481,69 MiB (+255,86 MiB), USS 380,16 MiB dan CPU 0,00%. PSS proses GPU bertambah dari 59,64 ke 191,91 MiB dan proses render dari 27,74 ke 93,12 MiB. WebDriver mengonfirmasi hanya tab kosong yang tersisa. Retensi dapat direproduksi tanpa membuka Room. Perbedaan terhadap workload lengkap mencakup efek Room, Fishing, dan selisih kondisi pengujian. Log pengukuran di `/tmp/alpaca-render-control.jsonl`.

## Penghitung internal pada putaran diagnostik

```sh
python3 -B benchmark-rendering.py ladybird ~/.local/opt/ladybird-2026.51.1/bin/ladybird-driver /tmp/alpaca-render-diagnostic --windowed --stats
```

`--stats` mengaktifkan logger bawaan Ladybird yang menulis JSONL per proses pada interval 100 ms. Cocokkan `time_ns` terakhir dari log sebelum waktu tiap fase pada stdout. PSS per proses di bawah berasal dari sampel akhir fase. Gunakan mode ini untuk diagnosis, karena sampling internal menambah pekerjaan selama benchmark.

| Fase | PSS total median (MiB) | PSS proses GPU (MiB) | Cache Skia (MiB) | glibc allocated GPU (MiB) | glibc free GPU (MiB) | PSS proses render (MiB) |
|---|---:|---:|---:|---:|---:|---:|
| Tab kosong | 228,60 | 59,51 | 0,00 | 14,38 | 0,79 | 28,08 |
| WorldCanvas Fishing | 880,50 | 283,40 | 75,06 | 79,12 | 31,46 | 202,54 |
| Kembali ke End | 702,36 | 280,92 | 70,90 | 75,77 | 34,82 | 196,93 |
| 1–5 detik setelah tutup | 682,30 | 272,97 | 8,08 | 63,86 | 46,72 | 184,45 |
| 31–35 detik setelah tutup | 592,45 | 273,01 | 8,08 | 63,86 | 46,72 | 114,82 |

Kenaikan PSS proses GPU sesudah tutup tab 213,50 MiB terhadap baseline terjadi meskipun penghitung cache Skia sudah turun ke 8,08 MiB. glibc melaporkan lebih banyak blok teralokasi dan ruang bebas di arena. Penghitung ini tidak menunjukkan call site atau residensi masing-masing alokasi. Proses render melaporkan 20 koleksi GC dibanding satu pada blank, dengan satu dokumen berstatus destroyed masih tercatat dari lima entri dokumen di sampel terakhir. `gc.live_external_bytes` yang dilaporkan adalah 47,08 MiB. Perlu pelacakan referensi untuk mengaitkan hitungan itu dengan dokumen atau objek tertentu. Bukti ada di `/tmp/alpaca-render-stats.jsonl` dan `/tmp/alpaca-render-stats/stats/`.
