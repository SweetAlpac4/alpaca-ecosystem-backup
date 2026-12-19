# Streaming Spotify tanpa Sonora GUI

**Hasil uji di Intel N100, 19 Desember 2026.** Pemutaran lokal Spotify lewat Soloist resmi berhasil diuji dengan akun aktif dan pairing Sonora yang sudah ada. TUI bisa mengirim perintah langsung dari terminal. Katalog dan playlist sudah diuji melalui PKCE. [Perbandingan satu panel](#mana-yang-lebih-ringan-untuk-satu-panel) [Instalasi dan pemulihan](../terminal/sonora/#spotify-tanpa-gui) · [Audit panel sebelumnya](terminal-performance.md)

## Pilihan arsitektur

| Pilihan | Temuan | Keputusan |
|---|---|---|
| A. CLI Sonora | Flatpak 0.55.0 mengirim perintah ke proses aplikasi. Tidak ada perintah untuk menjalankan server tanpa GPUI. | Pertahankan sebagai jalur desktop. |
| B. Ekstraksi Rust | Crate audio, model dan Soloist terpisah. Orkestrasi sesi, event, routing, antrean dan remote masih menggunakan state yang bergantung pada GPUI. | Memerlukan pemeliharaan fork dan kompatibilitas format akun. Tidak dibutuhkan untuk audio Soloist. |
| C. Spotify Soloist | Spotify menyediakan binary Linux headless. Proses ini melakukan autentikasi, unduh, dekode dan output audio di mesin ini. | Dipilih untuk streaming. Daemon panel menggunakan API WebSocket resmi. |

Sonora Flatpak yang terpasang dibangun dari [v0.55.0, ae0b5f8](https://github.com/sonorahq/sonora/tree/v0.55.0). Tag rilis terbaru saat audit sama. Perbandingan dengan [main 1ef68bb](https://github.com/sonorahq/sonora/tree/1ef68bb263ca3c42c4b004b21ae652f79f9bdae1) mencakup perubahan limiter dan mini player macOS. Kode Spotify dan Soloist tidak berubah di antara kedua revisi. Tidak ada opsi server headless baru di CLI. Tidak ada modifikasi upstream, redistribusi binary, atau PR ke Sonora.

### Batas GUI dan core upstream

- [main.rs](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/sonora/src/main.rs#L63-L233) menangani perintah remote sebelum startup GUI. [single.rs](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/sonora/src/single.rs#L75-L210) memiliki listener dan meneruskan permintaan ke pemilik state. Jalur aplikasi biasa membuat GPUI, tray dan window. Menjalankan CLI saja tidak menciptakan mesin pemutaran.
- [State](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/state/src) memegang Session, Playback, Queue, lirik dan remote MPRIS. [Provider Spotify](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/spotify/src) memiliki autentikasi, operasi katalog, playlist dan transport. [Engine](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/engine) dan [sound](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/sound) tidak bergantung langsung pada GPUI, tetapi tidak menyediakan keseluruhan layanan akun. [Artwork](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/artwork) dan [lyrics](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/lyrics) juga memiliki pipeline sendiri.
- [Soloist di upstream](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/soloist/src) mengelola instalasi, pairing, preferensi, proses, event dan sinkronisasi dengan antrean Sonora. [Spotify Soloist](https://developer.spotify.com/personal/documentation/soloist) juga bisa dijalankan langsung tanpa crate Rust tersebut. Penggunaan ulang executable menghindari build GPUI atau engine kedua. Tidak ada kesimpulan perbandingan kinerja bahasa Rust dan Python.
- Flatpak memiliki akses network, IPC, Wayland, fallback X11, PulseAudio, DRI, host baca-saja dan nama MPRIS Sonora. Mode pairing bersama menjalankan binary milik instalasi itu **di host, di luar sandbox Flatpak**. Direktori profil default ada di bawah data Sonora. Hanya Soloist yang membuka pairing miliknya. Ia dapat memperbarui status sesi dan berkas discovery seperti saat dijalankan oleh desktop. Tidak ada ekspor atau migrasi database. Mode terpisah memakai direktori datanya sendiri.
- Login desktop Sonora, pairing Soloist dan izin katalog Spotify Web API merupakan tiga hal berbeda. Pengendali ini tidak memakai OAuth client ID milik upstream. Jalur katalog opsional menggunakan [Authorization Code dengan PKCE](https://developer.spotify.com/personal/documentation/web-api/concepts/authorization-code-pkce-flow), callback loopback dengan state acak, token akses di memori dan refresh token di Secret Service. Hanya permintaan baca ke endpoint tetap yang diizinkan. Tidak ada endpoint Web API untuk kontrol playback di jalur ini.

## Jalur data dan lifecycle

```text
spotify-panel × N
       │ JSON per baris, soket Unix 0600 dalam direktori 0700
       ▼
sonora_daemon.py  ─── MPRIS org.mpris.MediaPlayer2.AlpacaSonora
       ├── Soloist 2.x ← WebSocket loopback → Spotify → audio Pulse / PipeWire
       ├── GStreamer untuk --local
       └── MPRIS + CLI bila Sonora desktop dipilih
```

Daemon memilih satu sumber. Mode Spotify memeriksa pemilik proses yang sudah ada dan memegang lock direktori profil. WebSocket Soup 3 berjalan dalam GLib. Port acak di 127.0.0.1 diverifikasi terhadap FD listener PID Soloist melalui procfs. Aplikasi tidak mengirim key lewat argv, environment atau soket panel. API WebSocket bawaan tetap dapat dijangkau proses lokal lain yang mengetahui port. Gunakan hanya pada host tepercaya. Lock ini mengoordinasikan panel Alpaca. Sonora desktop eksternal tidak tunduk pada lock Alpaca.

[Event Soloist](https://developer.spotify.com/personal/documentation/soloist/reference/websocket-api) membawa perubahan status, metadata, posisi, volume, opsi dan antrean. Perangkat yang belum aktif dapat menerima status dari perangkat lain. Panel mengabaikan status itu. Spasi mengaktifkan Soloist lalu meminta play setelah event perangkat aktif. Posisi diinterpolasi dengan jam monotonik. Penerimaan perintah saja belum membuktikan suara diputar. Uji langsung memeriksa node audio berdasarkan PID, sink keluaran dan energi spektrum.

Audio tidak melewati Python. Antrean kontrol lama memakai batas 4 MiB per klien. Tampilan menyimpan hingga 100 entri antrean, 10 hasil pencarian atau 500 entri daftar Web API. Gambar asli terbesar yang dikenal dari i.scdn.co dipilih tanpa resize tambahan. Batas satu sampul 8 MiB, satu unduhan aktif di loop GLib, tanpa redirect. Cache audio Soloist dibatasi 512 MB. Direktori cache panel mengikuti XDG_CACHE_HOME. Jalur pairing bersama membaca lirik yang telah ada di SQLite Sonora secara read-only dengan batas 1 MiB per record dan 4.096 baris. Lirik sinkron mempertahankan waktu dan romanisasi yang tersedia. Tidak ada unduhan lirik Spotify baru di API Soloist. Profil terpisah tidak mengakses SQLite Sonora.

Analisis audio menyaring node berdasarkan PID Soloist milik daemon. Satu pw-record melayani klien yang berlangganan spektrum. FFT stereo dan resolusi panel mengikuti [arsitektur sebelumnya](terminal-performance.md). Laju 16 kHz hanya untuk analisis. Audio keluaran memakai pengaturan Soloist. Tidak ada permintaan menurunkan bitrate. Kesetaraan PCM, bitrate efektif, EQ, normalisasi dan hasil pada DAC fisik belum diverifikasi.

Tanpa klien terakhir, jeda pembersihan 1,2 detik berlaku kecuali pengguna memilih melanjutkan pemutaran aktif. Soloist menerima TERM bila induknya mati. Jika pemutar yang sudah login gagal, daemon mencoba menyambung ulang sekali dengan batas satu percobaan per menit selama masih ada klien. Tidak ada jaminan pemutaran otomatis setelah crash. Tombol o memerlukan jeda dan menghentikan backend terlebih dahulu. Jika GUI dijalankan sendiri, kemunculan MPRIS Sonora mengalihkan sesi ke desktop. Dua pemilik bisa muncul singkat saat startup eksternal. GUI upstream tidak dapat menempel pada sesi daemon Alpaca.

## Cakupan verifikasi

| Fitur | Bukti | Batas |
|---|---|---|
| Login dan sesi | Login Soloist dari pairing Flatpak berulang kali tanpa browser | Pairing akun baru dan profil mandiri belum diuji |
| Play, pause, seek, lagu berikut / sebelumnya | Akun Spotify aktif, perubahan posisi dan identitas lagu melalui IPC, satu stream di sink uji | Uji tidak menilai onset akustik |
| Sampul, lirik dan spektrum | URI file sampul, baris lirik cache dan frame FFT nonnol di tiga putaran | Lagu yang belum dicache mungkin tanpa lirik. Pemeriksaan otomatis tidak mengukur presentasi pixel di layar fisik |
| Antrean | Panel menampilkan daftar dari Soloist | Penambahan antrean belum diuji langsung |
| Volume, shuffle, repeat | Bentuk perintah dan nilai batas diuji secara otomatis | Tidak mengubah setelan akun untuk menguji langsung |
| Web API | Fixture pencarian, daftar playlist, penelusuran rilisan artis, isi album dan playlist, PKCE state dan rotasi refresh token | Login dan baca katalog terverifikasi pada satu akun. Batas akun lain bisa berbeda |
| Musik lokal | Uji integrasi GStreamer dengan dua panel, MPRIS, PipeWire privat, playlist dan cleanup | Tidak memakai Spotify untuk uji ini |
| GUI | Sesi desktop yang sudah ada diukur, kemudian ditutup via menu Quit sebelum Soloist mandiri dimulai | Tidak ada klaim handoff mulus ke GUI |

## Benchmark di host

Ubuntu 26.04.1 LTS, Intel N100 empat inti, tmux, Python 3.14, Sonora Flatpak 0.55.0, Soloist Linux 2.0.0.40. Baseline [053e9da](https://github.com/SweetAlpac4/alpaca-ecosystem-backup/tree/053e9da) di desktop pengguna dengan GUI sudah terbuka dan sesi dijeda. Pengukuran hanya mengikutsertakan satu TUI uji beserta daemon terisolasi dan proses pemutar terkait. TUI produksi yang sudah terbuka tidak dimasukkan. TUI 47 × 28 dalam tmux privat tidak terpasang ke renderer Ghostty. Tidak memakai Xvfb. Pengujian headless menghapus DISPLAY dan WAYLAND_DISPLAY serta mengarahkan audio ke sink null PipeWire di host. Sesi desktop awal memakai rute audio yang sudah ada. Hasil tidak memisahkan biaya perangkat output dan beban sistem.

Tiga pengulangan, tujuh sampel berjarak sekitar satu detik. Setiap sel menunjukkan median dari median putaran / sampel tertinggi dalam KiB. RSS memakai proses terbesar. PSS, USS, SwapPss, Pss_Shmem dan thread dihitung untuk grup aplikasi. USS berasal dari Private_Clean + Private_Dirty. memory.current hanya dihitung sekali per cgroup berbeda dan mencakup biaya lain. Itu bukan memori yang boleh dijumlahkan dengan PSS. Kolom cgroup dapat lebih kecil karena halaman bersama dibebankan di tempat lain.

| Sesi | RSS maks | PSS | USS | SwapPss | Pss_Shmem | memory.current | Proses | Thread |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Desktop dijeda | 32308 / 32356 | 70248 / 70307 | 63748 / 63784 | 52976 / 52976 | 31 / 31 | 117864 / 120328 | 5 | 66 / 66 |
| Soloist siap | 44784 / 44824 | 76474 / 76552 | 55856 / 56212 | 0 / 0 | 4 / 4 | 49316 / 50300 | 4 | 26 / 33 |
| Desktop aktif + spektrum | 47332 / 47400 | 128769 / 128847 | 120932 / 121020 | 47284 / 47460 | 85 / 85 | 184816 / 191296 | 6 | 76 / 78 |
| Soloist aktif + spektrum | 64276 / 64296 | 100647 / 101751 | 77184 / 78384 | 0 / 0 | 71 / 71 | 66044 / 68728 | 5 | 36 / 41 |

| Sesi | CPU % satu inti | Write bytes, KiB | Δ PSS, KiB | Teks awal ms | Perintah ke node running ms |
|---|---:|---:|---:|---:|---:|
| Desktop dijeda | 2,50 / 2,50 | 0 / 4 | 12 / 20 | 101 / 108 | — |
| Soloist siap | 1,67 / 1,83 | 44 / 48 | 20 / 72 | 126 / 128 | — |
| Desktop aktif + spektrum | 15,17 / 15,33 | 28 / 60 | 172 / 532 | — | 246 / 1326 |
| Soloist aktif + spektrum | 16,17 / 17,00 | 60 / 60 | 148 / 1052 | 131 / 132 | 395 / 524 |

CPU dihitung dari selisih tick user dan sistem dalam enam detik nominal. Write bytes adalah selisih penghitung I/O proses yang tetap ada pada kedua ujung interval. Cache audio headless ditempatkan di tmpfs. Angka ini tidak mengukur total tulis SSD. Teks awal diperiksa lewat capture-pane. Login Soloist siap dalam 737 / 742 ms pada sesi idle. Baseline sudah login, tanpa pengukuran cold start GUI di seri ini. Deteksi stream memakai pw-dump secara berkala. Baseline memakai MPRIS Play. Mode baru menerima Spasi, mengaktifkan perangkat dan memulai pemutaran. Perbedaan ini memengaruhi latensi.

PSS aktif turun 21,8% dan USS aktif turun 36,2%. **Target penurunan PSS 30–50% belum tercapai.** PSS idle meningkat walaupun USS turun. Baseline memiliki SwapPss sekitar 46–52 MiB. Median PSS + SwapPss aktif 175985 KiB dan 100647 KiB. Angka gabungan ini mencakup halaman di swap. CPU idle turun, tetapi CPU aktif dalam seri pendek tersebut naik satu poin persentase. Salah satu interval aktif menunjukkan Soloist menghabiskan 9,17% satu inti dan TUI 4,33%. Nilai pembandingnya 7,33% dan 4,33%. Tidak ada bukti penurunan biaya decode. Tidak ada data jaringan per proses untuk baseline.

Seri ini dan sesi panjang menggunakan implementasi awal sebelum optimasi redraw dan penguatan pemeriksaan PID listener. Tiga batch 1.000 frame simulasi, 47 × 28, 14 pita pada 20 Hz, memberi waktu CPU 461,45 / 463,97 µs per frame sebelum optimasi dan 324,14 / 325,24 µs setelahnya. Maskot tetap pada 5 Hz. Perbandingan 300 frame pada tiga ukuran memeriksa kesamaan sel dan area klik. Hasil simulasi ini tidak mewakili biaya total streaming.

Uji dua TUI dengan spektrum memberikan PSS 112009 / 113065 KiB dengan satu stream. Dua proses bernama soloist muncul di kedua arsitektur. Proses utama memiliki stream dan listener. Proses lain merupakan helper pelaporan crash. Tidak ada proses sonora, renderer desktop atau pemetaan DRI yang teramati pada kedua proses Soloist saat pengujian headless. Ketiga pengulangan masing-masing mencatat 41 frame spektrum nonnol pada jendela sekitar dua detik. Menutup panel aktif tanpa opsi lanjut melepas output. Dengan opsi lanjut, daemon dan pemutar bertahan setelah 2,5 detik. Klien baru dapat masuk, menjeda lalu keluar. Pemeriksaan dua detik setelah penutupan terakhir menemukan nol proses uji, stream dan soket panel.

### Sesi 30 menit

Satu sesi Soloist dengan spektrum aktif menggunakan pairing yang sama. Sembilan kemunculan lagu termasuk lagu pertama. Dari 181 sampel berjarak 10 detik, **181 menunjukkan tepat satu stream lokal running** di sink virtual. Sebanyak 180 menunjukkan status Playing pada saat pengukuran. Satu status berbeda bertepatan dengan pergantian lagu. pw-record teramati di seluruh sampel walaupun PID berganti. Sampel berkala tidak mendeteksi setiap underrun. Tidak ada pengukuran bit-perfect atau xrun perangkat fisik.

| Ukuran | Median | Puncak |
|---|---:|---:|
| RSS proses terbesar, KiB | 71512 | 74804 |
| PSS grup, KiB | 110732 | 115312 |
| USS grup, KiB | 87980 | 92576 |
| SwapPss, KiB | 0 | 0 |
| Pss_Shmem, KiB | 95 | 95 |
| memory.current, KiB | 119536 | 154864 |
| Thread | 37 | 39 |

CPU proses yang teramati pada kedua ujung tiap interval rata-rata 12,65% satu inti. Penghitung write_bytes milik Soloist utama bertambah 4900 KiB dan daemon 256 KiB. Cache tmpfs mencapai sekitar 84 MiB setelah sesi. Pengambilan sampel ss terhadap soket TCP eksternal grup mencatat hingga 14064171 byte bytes_received pada soket yang masih terbuka di satu titik. Nilai tersebut bukan total lalu lintas karena soket dapat ditutup di antara sampel.

PSS naik dari 100718 ke 115012 KiB. USS daemon pada menit 0, 5, 10, 15, 20, 25 dan 30 berturut-turut 35956, 40232, 41748, 43076, 43940, 45228 dan 46368 KiB. USS utama Soloist naik dari 25792 ke 29744 KiB. Belum terbukti bahwa memori stabil untuk sesi tak terbatas. Hasil ini tidak cukup untuk menentukan porsi pertumbuhan dari allocator, TLS, pemrosesan lirik dan pergantian gambar. Setelah sesi berakhir, semua proses uji, stream dan soket panel hilang.

### Pengujian versi terpasang

Setelah sesi panjang, pengambilan sampul dipindahkan dari worker Python ke sesi Soup yang sama dengan WebSocket. Pembacaan bertahap 64 KiB dapat dibatalkan saat lagu berganti. Uji otomatis memeriksa kesamaan byte PNG dan pembatalan tanpa publikasi file. Perubahan ini belum menjalani pengulangan 30 menit, sehingga tidak ada klaim telah memperbaiki seluruh pertumbuhan memori.

Pada percobaan terpisah, menghentikan paksa proses Soloist milik sesi uji ketika idle menghasilkan satu pemutar pengganti yang berhasil mengeluarkan audio. Menghentikan paksa daemon saat aktif mengakhiri proses bawahannya. Panel terhubung kembali dengan satu daemon dan satu pemutar baru. Koneksi ulang tidak memaksa lagu langsung berjalan. Uji lanjut setelah q, penyambungan ulang, pause dan cleanup lulus. Tes katalog dengan akun dilakukan pada tahap integrasi di bawah.

Ekstensi GNOME Advanced Media Controller mengambil properti DesktopEntry dari MPRIS. Pengujian GJS pada sesi nyata berhasil membaca alpacasonora, menemukan entri desktop Alpaca Sonora dan membuka ikon alpacasonora.png. Entri memakai NoDisplay agar tidak menambah peluncur menu. Ikon ini milik pemutar Alpaca, sehingga tidak mengganti ikon terminal, Spotify resmi atau Sonora Flatpak.

### Uji ulang dengan pengambilan sampul melalui Soup

Tiga sesi per skenario, metode yang sama dengan seri awal. Versi ini memakai pembaruan parsial spektrum dan verifikasi listener. Tes unit berikutnya menambahkan pemeriksaan penutupan stream saat pembatalan. Satu uji langsung tambahan pada build terpasang memverifikasi dua klien, satu stream, spektrum dan cleanup. Rangkaian 61 tes otomatis serta integrasi lokal lulus. Satu uji Pinfetch pada putaran terdahulu terkena ProcessLookupError saat membaca PID anak yang baru berhenti. Pengulangan lulus tanpa perubahan Pinfetch.

| Ukuran median / puncak | Siap tanpa pemutaran | Aktif dengan spektrum |
|---|---:|---:|
| RSS terbesar, KiB | 42564 / 42644 | 69048 / 69064 |
| PSS grup, KiB | 72866 / 72914 | 104202 / 104845 |
| USS grup, KiB | 52656 / 52728 | 82184 / 82472 |
| SwapPss, KiB | 0 / 0 | 0 / 0 |
| Pss_Shmem, KiB | 4 / 4 | 71 / 71 |
| memory.current, KiB | 46684 / 47232 | 70640 / 71400 |
| Proses | 4 | 5 |
| Thread | 25 / 29 | 38 / 44 |
| CPU % satu inti | 2,17 / 2,33 | 11,33 / 13,83 |
| Write bytes, KiB | 44 / 44 | 56 / 60 |
| Δ PSS, KiB | 24 / 28 | 112 / 155 |
| Teks pertama, ms | 211 / 212 | 127 / 211 |
| Login siap, ms | 904 / 957 | 758 / 901 |
| Perintah ke node running, ms | — | 443 / 544 |

Dibandingkan baseline desktop aktif, median PSS turun **19,1%**, USS turun **32,0%** dan CPU turun dari 15,17 ke 11,33% satu inti. PSS idle dan median waktu mulai tetap lebih tinggi. Uji melibatkan lagu, waktu dan beban yang berbeda. Ini tidak membuktikan efek tunggal perubahan Soup, apalagi kesetaraan bitrate. Sampul tersedia dan spektrum mengirim 41, 41 dan 40 frame nonnol. Lagu dalam seri ini tidak memiliki lirik tersedia di cache. Target PSS belum tercapai.

## Validasi setelah integrasi katalog dan LRCLIB

Di laptop uji, aplikasi [Alpi’s Jukebox](https://github.com/SweetAlpac4/alpaca-portfolio/blob/e678dace/scripts/connect-spotify.mjs) menerima login PKCE melalui callback loopback yang sudah terdaftar. Skrip portfolio hanya meminta `user-read-playback-state`. Sonora memperoleh izin sendiri untuk `playlist-read-private` dan `playlist-read-collaborative`. [Pencarian](https://developer.spotify.com/personal/documentation/web-api/reference/search) memakai token yang sama dengan daftar playlist tanpa izin kontrol atau tulis. ID aplikasi bersifat bersama, penyimpanan token terpisah. Kuota dan pencabutan akses tingkat aplikasi bisa memengaruhi kedua klien. Dua tes Jukebox lulus. Endpoint produksi memberi HTTP 204 sebelum dan sesudah login saat idle. Respons itu belum menguji pembaruan token Vercel di masa depan.

Pencarian lagu, album dan artis, isi album, playlist akun dan isi playlist multipagina berhasil pada akun aktif. [Album per artis](https://developer.spotify.com/personal/documentation/web-api/reference/get-an-artists-albums) menolak limit 50 dengan HTTP 400. Limit 10 dan offset per 10 mengembalikan 49 rilisan dalam lima halaman. Pencarian dan playlist juga berhasil melalui IPC terpasang. Akses ke semua playlist milik pihak lain tidak dijamin.

[LRCLIB](https://lrclib.net/docs) mengembalikan 27 baris bertanda waktu dari metadata lagu di panel dan 47 untuk contoh publik. Pengujian ini memanggil penyedia langsung tanpa cache desktop. Batas respons 512 KiB, teks 256 KiB, 4.096 baris. Daemon membagikan hasil lagu saat ini ke panel tanpa menyimpan arsip. Tidak semua rekaman tersedia atau sinkron secara akurat.

### USS buffer sampul

Dua fungsi lokal untuk membaca dan menerima potongan data menyimpan referensi satu sama lain. Akibatnya buffer bisa bertahan sampai Python menjalankan pengumpulan sampah siklik. Kini operasi GIO yang tertunda memegang callback objek pembaca. Tes referensi lemah memeriksa pelepasan sesudah selesai dan batal.

Tiga proses baru per versi, masing-masing 61 kali membaca PNG 1.114.385 byte lewat Gio.MemoryInputStream di tmpfs dan memverifikasi kesamaan byte. Angka dalam KiB menunjukkan median sampel pertama, median puncak, puncak tertinggi dan median sesudah GC eksplisit di akhir.

| Pembaca | Awal | Median puncak | Maksimum | Sesudah GC |
|---|---:|---:|---:|---:|
| 7bd1765 | 23596 | 90408 | 90432 | 22840 |
| Baru | 22536 | 23908 | 23912 | 23908 |

Jalankan `python3 tests/sonora_cover_bench.py` dari akar repo. Tambahkan path checkout 7bd1765 sebagai argumen untuk pembanding. Versi skrip ini memuat unittest.mock sehingga angka absolut berbeda sedikit dari prototipe. Uji mengisolasi buffer tanpa jaringan atau dekode. Sesi 30 menit terdahulu mendahului pembaca Soup. Masalah siklus ini tidak menjelaskan pertumbuhan pada sesi lama dan uji panjang terbaru belum dilakukan.

### Regresi di Intel N100

64 tes otomatis serta uji lokal GStreamer, MPRIS, antrean dan pembersihan lulus. Tiga sesi akun nyata dengan dua panel di sink virtual menghasilkan satu daemon, satu stream audio Soloist, spektrum nonnol, tanpa proses Sonora GUI. Setiap sesi uji melepaskan soket dan proses. Median / maksimum untuk dua panel adalah PSS 117387 / 118192 KiB, USS 94276 / 94916 KiB, siap 905 / 2192 ms dan waktu Spasi hingga node aktif 430 / 440 ms.

### Mana yang lebih ringan untuk satu panel?

Baseline GUI di atas dibandingkan dengan tiga pengulangan baru dari program terpasang dengan LRCLIB aktif, profil bersama, satu TUI, sink virtual dan spektrum saat bermain. Tiap pengulangan mengambil tujuh sampel berjarak satu detik setelah siap, lalu tujuh lagi setelah spektrum nonnol. CPU dari selisih tick seluruh grup dibagi waktu monotonik aktual. Sel menunjukkan median / maksimum.

| Skenario | PSS KiB | USS KiB | CPU % satu inti | Thread | Proses |
|---|---:|---:|---:|---:|---:|
| GUI dijeda + TUI | 70248 / 70307 | 63748 / 63784 | 2,50 / 2,50 | 66 / 66 | 5 |
| Soloist siap + TUI | 72501 / 72668 | 52484 / 52640 | 2,45 / 3,27 | 25 / 33 | 4 |
| GUI aktif + TUI | 128769 / 128847 | 120932 / 121020 | 15,17 / 15,33 | 76 / 78 | 6 |
| Soloist aktif + TUI | 105596 / 106503 | 82856 / 83848 | 19,23 / 25,90 | 38 / 41 | 5 |

Saat streaming, Soloist memakai PSS 18,0% lebih rendah dan USS 31,5% lebih rendah. CPU aktif lebih tinggi 4,06 poin pada seri ini. CPU Soloist bervariasi dari 19,03 hingga 25,90% dibanding median 11,33% pada seri terdahulu. Tidak ada isolasi pengaruh frekuensi CPU, kondisi sistem, lagu atau akses lirik. Saat idle, PSS Soloist lebih tinggi 2,2 MiB dan USS lebih rendah 11,0 MiB. Desktop sudah login dan sebagian memorinya ada di swap, sedangkan SwapPss Soloist nol. Waktu tampil teks pada pengujian lama tidak mengukur cold start GUI. Tidak ada bukti keunggulan CPU yang konsisten atau penurunan PSS sebesar 30%.

## Reproduksi

Jalankan dari akar repo. Dua perintah pertama tidak memerlukan akun Spotify.

```sh
python3 -m unittest discover -s tests
tests/sonora_local_smoke.sh
```

[Tes akun langsung](../tests/sonora_spotify_smoke.py) mengaktifkan perangkat, memutar lalu menjeda musik di akun yang sudah dipasangkan. Riwayat dan posisi pemutaran dapat berubah. Gunakan setelah menginstal branch ini dan menutup semua pemutar. Siapkan sink virtual Pulse yang terlihat oleh PipeWire. Di Ubuntu dengan pipewire-pulse dan pipewire-bin tersedia, contoh berikut membuat sink sementara di subshell dan membersihkannya saat selesai. Pastikan perangkat output pribadi tetap dipilih sebagai default.

```sh
(
  set -e
  sink="alpaca_soloist_check_$$"
  pw-cli create-node adapter "{ factory.name=support.null-audio-sink node.name=$sink media.class=Audio/Sink object.linger=true priority.session=1 audio.position=[ FL FR ] }"
  sleep 1
  node=$(pw-dump -N | python3 -c 'import json,sys
print(next(n["id"] for n in json.load(sys.stdin) if (n.get("info") or {}).get("props",{}).get("node.name")==sys.argv[1]))' "$sink")
  trap 'pw-cli destroy "$node"' EXIT
  python3 tests/sonora_spotify_smoke.py --profile spotify-sonora --sink "$sink"
)
```

Host audit memakai adapter `support.null-audio-sink` yang dibuat memakai pw-cli dan dihapus berdasarkan ID setelah tes. Skrip memerlukan sink jenis itu. Pakai profil `spotify` untuk pairing mandiri. Ulangi tiga kali bila membandingkan build. Skrip menguji pemutar yang terpasang serta keluaran audio dan melaporkan snapshot dua klien. Untuk mengulang seri tabel, gunakan satu klien, mulai pengamatan saat login siap atau sesudah Spasi menghasilkan node running dan tombol v dipilih. Ambil tujuh sampel smaps_rollup, stat, io, serta memory.current tiap detik. Hitung perubahan CPU dan tulis dari sampel pertama hingga terakhir untuk PID yang sama. Untuk uji ketahanan, gunakan 181 sampel dengan jeda 10 detik. Jangan mencatat payload WebSocket, URL callback, metadata pribadi atau kredensial.
