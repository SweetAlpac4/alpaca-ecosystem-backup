# Audit Pinfetch dan Sonora TUI

19 Desember 2026 · Baseline [2161f8d](https://github.com/SweetAlpac4/alpaca-ecosystem-backup/tree/2161f8d) · [Panduan Pinfetch](../terminal/pinfetch/) · [Panduan Sonora](../terminal/sonora/) · [Paket Ubuntu](../REQUIREMENTS.md#sonora)

**PSS satu panel Pinfetch turun 22,5%**. CPU satu panel musik saat offline turun dari 0,743% ke 0,272% satu inti pada interval kedua. Pemutaran tanpa GUI berhasil untuk berkas lokal. Saat audit awal, Spotify memerlukan Sonora desktop. [Pengujian berikutnya dengan Soloist](sonora-spotify.md) mencakup streaming Spotify tanpa GUI dan katalog Web API. Angka GUI dan pemutaran WAV tidak bisa dipakai untuk menghitung penghematan streaming Spotify.

## Arsitektur yang diuji

### Pinfetch

- Satu proses Python per header. Jalur `panel` melewati parser CLI. Proses ini menyimpan baris ANSI, posisi dan petak siluet kucing. Refresh biasa mengirim baris berubah dan memulihkan area kucing. Resize atau penggantian gambar memicu gambar ulang penuh. Klik, 12 pose, jadwal animasi, pilihan tema, kalender GitHub dan layout lama tetap ada.
- `kitten icat` menentukan skala dan mendekode GIF. Cache lokal menyimpan piksel yang sudah dipilih icat, perintah frame dan waktu tayang. SHA-256 mencakup isi sumber, geometri, opsi dan identitas berkas executable. Frame sama menggunakan offset yang sama. Setiap panel mendapat ID baru. Ghostty membaca direktori privat melalui [protokol grafis Kitty](https://sw.kovidgoyal.net/kitty/graphics-protocol/) dengan `t=f`, `S` dan `O`. Tidak ada worker dekode menetap.
- Satu penulis memublikasikan entri dengan rename atomik. Cache 96 MiB, maksimal 48 MiB per entri termasuk cadangan header, masa tenggang 60 detik sebelum eviksi. Cache hangat dapat digunakan proses lain. Format tak dikenal, SSH, kegagalan I/O, cache penuh atau lock sibuk lebih dari 500 ms memakai jalur icat biasa. Batas ini berlaku untuk cache Pinfetch. Berkas transfer sementara yang dikelola icat pada jalur fallback tetap memerlukan terminal yang membacanya.
- Kode mempertahankan opsi `exit-unattached` server tmux privat, pemeriksaan pane terakhir dan pemeriksaan header atomik yang sudah ada. EOF, HUP dan TERM mengakhiri panel. Perintah konten berjalan dalam grup proses tersendiri, sehingga timeout atau penutupan panel juga menghentikan anak shell yang masih dalam grup. Perintah yang sengaja melepaskan diri dengan sesi baru di luar jaminan itu.
- Cache kalender tetap satu snapshot per akun OS dengan TTL satu jam dan jeda percobaan ulang lima menit. File penulisan sementara dibersihkan jika publikasi gagal. Tidak ada perubahan pada berkas GIF, Mayrell, konfigurasi tmux, Ghostty, atau Ramtop.

### Sonora

```text
spotify-panel × N ── soket Unix privat ── sonora_daemon.py
                                         ├─ mode desktop → MPRIS + CLI → Sonora Flatpak
                                         └─ mode lokal   → Gst playbin → pulsesink → audio
Spektrum aktif ← satu FFT stereo ← pw-record ← stream sumber terpilih
```

Daemon memegang lock direktori selama listener hidup. Panel terhubung kembali setelah putus. Antrean kirim dibatasi 4 MiB per klien, frame spektrum untuk klien tertinggal dilewati sesuai perilaku awal. Status dan lirik hanya untuk lagu aktif. Panel menyimpan satu penempatan sampul dan 128 hasil pemotongan string pendek. Saat idle, perubahan pemilik nama MPRIS menggantikan polling atas pemutar yang tidak ada. Gambar maskot offline membandingkan sel pada setiap tick 5 Hz. Kontrol dan status yang berubah tetap segera digambar.

Untuk spektrum, satu pembaca mengamati output saat ada pelanggan dan pemutaran aktif. Pengambilan sampel 16 kHz, stereo 16 bit, jendela Hann 2.048 frame, timer 50 ms. NumPy memakai ulang buffer masukan, magnitudo dan jumlah kumulatif. Lebar berbeda berbagi transformasi. Angka ini berlaku untuk analisis visual saja. Jalur audio tidak melalui FFT atau resampling visualizer. Setelah pengguna meninggalkan spektrum, pembaca berhenti. Modul NumPy dan buffer kecilnya tetap dimuat sampai daemon berakhir.

**Desktop.** Pada baseline, menjalankan panel menghubungkan MPRIS dengan `NO_AUTO_START`. Instruksi peluncuran GUI di kode panel berasal dari tombol `o` atau klik yang setara. Audit tidak mereproduksi GUI terbuka otomatis hanya karena panel dimulai. Pemilihan lagu kini meneruskan nilai kolom JSON ke `Choice`. Sebelumnya ekspansi posisional pada dictionary meneruskan nama kolom. Panel tetap menggunakan perintah resmi untuk pencarian, playlist, antrean, putar dan lirik. Koreksi spasi lirik hanya membuka cache SQLite Sonora dengan `mode=ro` bila perlu.

**Batas upstream.** Flatpak `io.github.nolight132.sonora` 0.55.0, tag `v0.55.0`, commit `ae0b5f8`. [Cabang perintah remote](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/sonora/src/main.rs#L83-L96) menghubungi [soket aplikasi yang sedang berjalan](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/sonora/src/single.rs#L141-L151). Tanpa pemilik soket, uji `--json current` keluar dengan kode 3 dan tidak memulai GUI. [Pemilik utama](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/sonora/src/main.rs#L135-L233) membuat aplikasi GPUI, tray dan jendela sebelum memulihkan sesi. Crate [engine](https://github.com/sonorahq/sonora/tree/v0.55.0/crates/engine) dan sound terpisah, tetapi orkestrasi akun, pemutaran, antrean, MPRIS dan [Soloist](https://github.com/sonorahq/sonora/blob/v0.55.0/crates/state/src/soloist.rs) masih diatur aplikasi. Tidak ada opsi server headless di CLI versi ini. Memakai Soloist saja tidak menyediakan antarmuka akun, pencarian dan playlist Sonora.

Pilihan untuk Spotify adalah dukungan service resmi di upstream atau memisahkan state non-GPUI di fork yang mengikuti perubahan provider, login, penyimpanan sesi, CLI dan format IPC. Keduanya perlu uji akun serta kompatibilitas audio tersendiri. Implementasi ini tidak menyalin token, mengubah database login, menjalankan jendela tersembunyi atau melewati pembatasan layanan.

**Lokal.** `--local FOLDER` memuat GStreamer hanya saat diminta. Video, subtitle dan visualisasi playbin dimatikan. Audio memakai PulseAudio atau pipewire-pulse. Pemilihan stream lokal dibatasi ke nama dan PID daemon. Kontrol dasar dan metadata diekspor lewat `org.mpris.MediaPlayer2.AlpacaSonora`. Desktop yang memperoleh nama Sonora mengambil alih sesi. Opsi `--keep-playing` menjaga daemon selama antrean lokal diputar. Ketika status berhenti atau dijeda tanpa klien, timeout 1,2 detik berlaku. Antrean lokal dan posisi tidak dipulihkan setelah crash. Login serta persistensi akun Spotify tetap milik Flatpak.

## Metode

Ubuntu 26.04.1 LTS x86-64, Intel N100 empat inti, RAM 7.322.656 KiB, Python 3.14, tmux 3.6, Ghostty 1.4.0, Zsh. Salinan instalasi dan direktori runtime terpisah. Uji pendek bergantian antara baseline dan kandidat. Seri yang mencampur proses dua uji berbeda atau tidak menemukan kitten di PATH dibuang. Tabel panel memakai pengukuran ulang dengan direktori terpisah dan transfer GIF terverifikasi.

Nilai **median / puncak teramati** dari tiga pengulangan, kecuali jika disebutkan lain. Memori dalam KiB. Untuk pengukuran berkala, median diambil dari median tiap putaran dan puncak dari sampel terbesar. Puncak dapat melewatkan proses singkat di antara sampel. RSS adalah RSS proses terbesar dalam kelompok pada setiap sampel. PSS dijumlahkan sesuai porsi bersama, USS memakai Private_Clean + Private_Dirty. SwapPss dan Pss_Shmem diambil dari `/proc/PID/smaps_rollup` sesuai [metode Ramtop](../apps/ramtop/#membaca-memory-inspector). Jumlah pemetaan memfd bukan jumlah byte unik.

`memory.current` dan `memory.stat:shmem` diambil sekali per cgroup unik, tanpa menambahkan PSS ke angka itu. Biaya file cache, tmpfs dan kernel dapat dibebankan ke grup berbeda dari pemakai halaman. Selisih terhadap PSS tidak langsung menunjukkan kebocoran. CPU 100% setara satu inti.

### Panel dalam tmux

Server privat, lebar 159 kolom untuk header atau 47 × 28 untuk musik. Dua panel berarti dua pane atau window di server uji, termasuk dua header yang sengaja dibuat untuk mengukur pemakaian bersama. Pengukuran mulai 0,6 detik setelah teks pertama terdeteksi, 12 sampel dengan jeda nominal satu detik. CPU dihitung dari selisih `cpu.stat:usage_usec` terhadap interval nominal 0–2 dan 3–11 detik, sehingga waktu sampling ikut memengaruhi estimasi. Interval kedua mencakup awal jalan kucing dan refresh sistem 10 detik. Kedua interval Sonora di sini offline dengan maskot aktif.

| Panel | RSS maks/proses | PSS | USS | cgroup | shmem cgroup | proses / thread tetap |
|---|---:|---:|---:|---:|---:|---:|
| Pinfetch ×1 awal | 23252 / 23308 | 11248 / 11265 | 10524 / 10532 | 32148 / 36604 | 21224 / 21224 | 1 / 1 |
| Pinfetch ×1 baru | 20796 / 20844 | 8720 / 8721 | 7984 / 7992 | 8152 / 8160 | 0 / 0 | 1 / 1 |
| Pinfetch ×2 awal | 23264 / 23284 | 22376 / 22393 | 21036 / 21056 | 64040 / 64496 | 42448 / 42448 | 2 / 2 |
| Pinfetch ×2 baru | 20864 / 20896 | 17328 / 17341 | 15980 / 15988 | 16260 / 16300 | 0 / 0 | 2 / 2 |
| Musik ×1 awal | 33224 / 33236 | 26508 / 26643 | 24708 / 24852 | 25392 / 25804 | 0 / 0 | 2 / 5 |
| Musik ×1 baru | 32476 / 32608 | 25350 / 25373 | 23872 / 23876 | 24576 / 24592 | 0 / 0 | 2 / 5 |
| Musik ×2 awal | 33156 / 33260 | 36183 / 36270 | 33780 / 33916 | 34720 / 34724 | 0 / 0 | 3 / 6 |
| Musik ×2 baru | 32516 / 32520 | 34009 / 34011 | 32096 / 32104 | 33132 / 33168 | 0 / 0 | 3 / 6 |

| Panel | Teks pertama, ms | CPU awal, % | CPU interval kedua, % | Δ PSS akhir − awal |
|---|---:|---:|---:|---:|
| Pinfetch ×1 awal | 176 / 185 | 0,059 / 0,069 | 0,537 / 0,572 | 12 / 132 |
| Pinfetch ×1 baru | 126 / 132 | 0,055 / 0,068 | 0,65 / 0,733 | 4 / 4 |
| Pinfetch ×2 awal | 214 / 250 | 0,115 / 0,13 | 1,174 / 1,243 | 24 / 24 |
| Pinfetch ×2 baru | 187 / 193 | 0,109 / 0,115 | 1,183 / 1,367 | 4 / 4 |
| Musik ×1 awal | 118 / 139 | 0,645 / 0,745 | 0,743 / 0,788 | 7 / 98 |
| Musik ×1 baru | 110 / 127 | 0,248 / 0,292 | 0,272 / 0,293 | 0 / 0 |
| Musik ×2 awal | 111 / 122 | 1,161 / 1,537 | 1,414 / 1,446 | 6 / 9 |
| Musik ×2 baru | 125 / 131 | 0,556 / 0,599 | 0,492 / 0,525 | 0 / 1 |

SwapPss, Pss_Shmem, pemetaan memfd dan ukuran file biasa di runtime privat bernilai nol pada tabel panel. Sesudah 1,7 detik dari penutupan server tidak ada lagi proses panel, daemon, atau soket Sonora dalam pengulangan valid. Startup dua panel musik melambat 14 ms pada median dan 9 ms pada puncak. Pada seri sebelumnya median sempat membaik dari 117 ke 106 ms dengan puncak naik dari 124 ke 215 ms. Belum ada bukti perbaikan konsisten pada startup dua klien. Angka tersebut mencakup penjadwalan tmux dan polling teks, bukan waktu presentasi GPU.

**Transfer GIF.** Tmux tanpa terminal pembaca meninggalkan 33 berkas icat Ayame di `/dev/shm` sebesar 21.224 KiB alokasi per panel awal. Ghostty aktif membacanya dan menghapusnya. Karena itu penurunan besar shmem di tabel tidak mewakili penghematan RAM permanen di desktop. Satu cache hasil dekode ukuran uji menggunakan 21.676.186 byte di disk dan dapat dibaca bersama. Cache Ghostty dengan sel berbeda sekitar 8,1 MiB. Cache di tmpfs tetap memakai RAM. Uji terpisah sampai `PINFETCH_LOG` mencatat pengiriman gambar selesai menghasilkan **583 / 603 ms** awal, **558 / 590 ms** cache dingin, dan **136 / 137 ms** cache hangat. Tiga putaran memakai direktori cache baru masing-masing, diikuti replay dengan geometri sama. Ini mengukur pengiriman oleh panel, bukan waktu tampil di layar fisik.

Dalam interval kedua, pemakaian CPU grup Pinfetch naik 0,113 poin persentase untuk satu panel dan 0,009 untuk dua panel. Seri sebelumnya, sebelum perbaikan sel tmux dan dengan beban sistem berbeda, menunjukkan penurunan relatif 6,2% dan 10,5%. Target penurunan CPU 20–40% tidak tercapai. Interval pendek memuat satu refresh Fastfetch dan bagian acak dari animasi kucing. Uji terpisah mengonfirmasi panel berada di scope `tmux-spawn` sendiri, terpisah dari server dan pengukur.

Untuk mengukur lebih banyak siklus, satu panel awal dan satu panel baru berjalan bersamaan di dua server privat. Tiga putaran 240 detik dimulai dua detik setelah teks pertama. Waktu CPU untuk panel dan server berasal dari `/proc/PID/schedstat`, waktu anak dari cutime + cstime proses panel dan waktu grup dari `cpu.stat`. Grup sudah mencakup anak sehingga kolom ini tidak dijumlahkan.

| % satu inti | Awal | Baru |
|---|---:|---:|
| Proses panel | 0,1867 / 0,1950 | 0,1884 / 0,1910 |
| Anak yang ditunggu panel | 0,3250 / 0,3333 | 0,3167 / 0,3292 |
| Grup panel | 0,5189 / 0,5191 | 0,5020 / 0,5144 |
| Server tmux | 0,1952 / 0,2035 | 0,1962 / 0,1965 |

Grup panel turun sekitar 3,3% relatif. Anak menghabiskan sekitar 63% dari waktu CPU grup. Angka ini mencakup pemutakhiran info sistem. Mengubah bahasa implementasi panel tidak menghapus biaya itu. Angka proses panel dan server nyaris sama. Sel tambahan tmux pada akhir empat menit mencapai 415863 / 458344 byte pada baseline dan 30130 / 31188 byte pada versi baru.

### Alokasi sel tmux

Walau riwayat gulir kosong, penyimpanan sel Unicode di server tmux bertambah setiap kali kucing berjalan. Pada [tmux 3.6](https://github.com/tmux/tmux/blob/3.6/grid.c#L632-L667), penghapusan parsial dengan EL atau ECH dapat membuang referensi ke slot sel tambahan. Menulis spasi di area teks Ghostty memungkinkan tmux memakai ulang slot itu. Di panel musik dalam tmux, atribut nonvisual `A_PROTECT` pada latar membuat ncurses menulis spasi. Tidak ada perubahan konfigurasi terminal.

[Tes grid](../tests/bench_tmux_grid.py) menjalankan 5.000 langkah dengan jadwal simulasi 110 ms, seed 12 dan teks tetap untuk Pinfetch 159 × 10 tanpa GIF. Maskot musik offline 47 × 28 memakai 5 Hz. Kolom terakhir `#{history_all_bytes}` menunjukkan byte sel tambahan, hanya satu bagian dari memori server. Ketiga pengulangan memberi angka sama, sehingga median dan puncak pada langkah terakhir identik.

| Panel | Awal, langkah 1.000 | Awal, langkah 5.000 | Baru, langkah 1.000 | Baru, langkah 5.000 |
|---|---:|---:|---:|---:|
| Pinfetch | 364366 | 1795886 | 18147 | 28819 |
| Sonora | 41584 | 158769 | 12857 | 12857 |

### Waktu CPU per operasi

Tiga batch dengan [skrip benchmark](../tests/bench_panels.py), satuan µs, layar simulasi 47 × 28. Puncak adalah rata-rata batch paling lambat. Tidak termasuk I/O terminal, dekode sampul atau audio perangkat.

| Operasi | Awal | Baru |
|---|---:|---:|
| Maskot offline | 421,01 / 421,19 | 126,57 / 126,96 |
| Lagu dan lirik | 392,30 / 395,96 | 245,13 / 248,16 |
| UI spektrum | 566,75 / 569,39 | 313,99 / 321,52 |
| FFT stereo dua lebar | 201,63 / 203,14 | 179,02 / 179,15 |
| Potong teks Unicode | 438,25 / 453,65 | 27,74 / 28,27 |
| Kompresi 12 pose | 11168,15 / 11264,30 | 5404,43 / 5419,89 |

Rust dipertimbangkan untuk loop gambar, jadwal, rendering, IPC, lifecycle dan spektrum. Dekode sudah dilakukan icat, kompresi oleh zlib, FFT oleh NumPy, audio oleh GStreamer. Penghematan terukur diperoleh dengan membuang kerja berulang dan memanfaatkan implementasi native itu. Tidak ada prototipe Rust yang diukur, sehingga tidak ada klaim perbandingan bahasa. Tidak ditambahkan binary atau toolchain baru.

### Audio lokal tanpa GUI

Tiga sesi D-Bus, PipeWire, WirePlumber dan pipewire-pulse privat. Monitor perangkat fisik dimatikan di sesi uji. Sink virtual hanya menerima audio uji. Tidak ada DISPLAY, WAYLAND_DISPLAY atau proses Sonora desktop. WAV 440 Hz, PCM 16 bit stereo 48 kHz, 35 detik. FLAC 880 Hz stereo 44,1 kHz, 3 detik. Sampul PNG, LRC sintetis dan M3U berada di folder sementara. Pengambilan sampel dilakukan saat setiap tahap tercapai. CPU adalah estimasi dari tick proses selama sekitar satu detik untuk lagu dan dua detik untuk spektrum. Cgroup di bawah juga memuat infrastruktur audio uji, tmux dan pengukur. Kolom proses dan PSS hanya memuat panel, daemon dan pw-record jika aktif.

| Tahap | RSS maks/proses | PSS | USS | Pss_Shmem | cgroup / puncak | shmem cgroup | proses / thread | CPU % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Folder siap | 46700 / 46800 | 37009 / 37071 | 35276 / 35316 | 0 / 0 | 60116 / 61216 | 24 / 44 | 2 / 5 | — |
| WAV, sampul dan lirik | 51832 / 51912 | 41666 / 41720 | 39772 / 39772 | 28 / 28 | 56768 / 56852 | 200 / 220 | 2 / 11 | 1 / 3 |
| Spektrum aktif | 65480 / 65524 | 56343 / 56392 | 53196 / 53200 | 83 / 83 | 69032 / 69320 | 216 / 236 | 3 / 14 | 4 / 4,5 |
| Dua TUI, satu spektrum | 65480 / 65528 | 64789 / 64922 | 61440 / 61464 | 83 / 83 | 78088 / 78240 | 216 / 236 | 4 / 15 | 4 / 4,5 |
| Lanjut setelah q | 67180 / 67232 | 44194 / 44213 | 42504 / 42524 | 28 / 28 | 60136 / 60204 | 204 / 224 | 1 / 11 | — |

Folder pertama siap dalam 391 / 405 ms. SwapPss nol. Jumlah pemetaan memfd pada lima tahap berturut-turut adalah 0, 1, 17, 17 dan 1. Setelah menutup klien, tidak ada pw-record. Satu daemon hanya bertahan saat dipilih dan sedang memutar. Menjeda lalu menutup panel terakhir mengakhiri sesi. Tanpa opsi lanjut, menutup panel saat bermain juga melepas stream. Kualitas suara melalui perangkat fisik dan bitrate Spotify belum diuji.

Tabel memakai pengukuran sebelum penyetelan terakhir waktu sambung visualizer. Saat sumber berganti, playbin mengganti node audio. Menunggu EOF pembaca lama menunda tampilan pita frekuensi baru. Daemon kini memberi ID berbeda pada setiap pemuatan, segera melepas pembaca lama, menunggu 100 ms dan mencoba ulang lebih cepat hanya selama detik pertama. Untuk 12 pergantian WAV ↔ FLAC, waktu perintah sampai pita frekuensi yang benar melebihi 0,4 turun dari **1364 / 1417 ms** menjadi **458,5 / 565 ms**. Ini mengukur respons visualizer, bukan latensi onset suara.

Uji ulang tiga sesi setelah perbaikan sambungan juga lulus. Saat itu ada sesi uji audio terisolasi lain yang berbagi halaman pustaka. PSS median / puncak menjadi 35246 / 35484 KiB saat folder siap, 39318 / 39374 KiB saat lagu berjalan, 51843 / 56378 KiB saat spektrum aktif dan 60184 / 60413 KiB dengan dua panel. Startup 468 / 537 ms. Perbedaan beban dan pembagian halaman membuat selisih dua seri ini tidak dapat diatribusikan ke perbaikan visualizer.

**Pergantian lagu berulang.** Tiga sesi lima menit per versi backend lokal memakai M3U WAV dan FLAC bergantian, dua TUI dan satu spektrum. Ada 61 sampel per sesi. Sebelum perbaikan pergantian stream dan grid, PSS gabungan median / puncak 67947 / 69447 KiB. Sesudahnya 68621 / 69669 KiB. Pembaca spektrum ikut teramati dalam 169 dari 183 sampel awal dan 179 dari 183 sampel baru. Pembaca dilepas saat berganti node. Metrik ini tidak mengukur kontinuitas suara.

USS daemon pada tiga putaran baru bertambah 1508, 1376 dan 1232 KiB dari menit pertama ke menit kelima. Pertambahan pada menit terakhir 172, 236 dan 148 KiB. Memori belum sepenuhnya stabil saat uji berakhir. Data belum bisa membedakan retensi oleh allocator, pustaka audio dan kebocoran jangka panjang. Keenam sesi melepas seluruh proses panel, daemon, pembaca serta stream output dalam pemeriksaan dua detik setelah tutup. Sesi gabungan 30 menit menguji mode offline, sehingga tidak menjawab pertumbuhan ketika lagu terus berganti.

### Sonora GUI dibuka manual

Tiga peluncuran Flatpak 0.55.0 di Xvfb, jaringan dimatikan, direktori data, cache dan runtime sementara di dalam sandbox. Profil kosong tanpa login. Enam pengamatan berjarak satu detik per sesi. Jendela terdeteksi setelah 447 / 849 ms. Proses utama memiliki RSS 235938 / 243184 KiB, PSS 233002 / 240248 KiB, USS 232074 / 239320 KiB, Pss_Shmem 19088 / 21412 KiB dan SwapPss nol. Hingga 58 thread dan 32 pemetaan memfd. Cgroup 117454 / 394292 KiB, termasuk shmem 21908 / 24312 KiB. CPU rata-rata fase startup per putaran 149,2 / 150,4% satu inti dengan rendering software. Angka ini mencakup startup dan pemanasan cache, bukan keadaan stabil. Panel tidak mengubah Flatpak sehingga hanya ada satu seri referensi GUI.

### Ghostty, Zsh, tmux, Pinfetch, Sonora dan Ramtop bersamaan

Satu sesi 30 menit per versi di Xvfb. Ghostty menjalankan Pinfetch dan panel musik offline dengan maskot aktif. Ramtop terbuka di layar virtual yang sama. Terdapat 181 sampel per sesi dengan jeda 10 detik ditambah waktu pengukuran. Tabel memakai median / maksimum sampel. CPU adalah rata-rata tick proses selama 1.800 detik nominal. Kolom terakhir menunjukkan PSS + SwapPss pada menit pertama dan akhir untuk melihat perpindahan ke swap. Angka itu bukan jumlah RAM fisik.

| Proses | RSS | PSS | USS | SwapPss | Pss_Shmem | CPU % | PSS + SwapPss |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ghostty awal | 316780 / 332356 | 229209 / 251799 | 212976 / 219264 | 0 / 138864 | 19515 / 19515 | 155,431 | 248069 → 229037 |
| Ramtop awal | 190096 / 201424 | 106060 / 125628 | 90472 / 94848 | 0 / 81544 | 1488 / 1488 | 0,001 | 125624 → 105040 |
| tmux klien awal | 7188 / 7188 | 1019 / 1173 | 516 / 520 | 0 / 580 | 0 / 0 | 0,0 | 1125 → 1024 |
| tmux server awal | 6936 / 8004 | 3161 / 4233 | 2748 / 3816 | 0 / 368 | 0 / 0 | 0,253 | 1592 → 4485 |
| Pinfetch awal | 23804 / 23804 | 11602 / 11964 | 11092 / 11092 | 0 / 5784 | 0 / 0 | 0,142 | 11769 → 11624 |
| TUI awal | 23656 / 23656 | 10947 / 11365 | 10380 / 10384 | 0 / 7608 | 0 / 0 | 0,376 | 11179 → 10970 |
| Daemon awal | 33436 / 33448 | 16757 / 17306 | 15952 / 16120 | 0 / 10100 | 0 / 0 | 0,012 | 17172 → 16656 |
| Ghostty baru | 177596 / 332888 | 105277 / 243682 | 80504 / 217512 | 133348 / 140988 | 19434 / 19446 | 111,921 | 233707 → 235857 |
| Ramtop baru | 111240 / 202052 | 41351 / 120283 | 17476 / 94544 | 76936 / 81488 | 1554 / 1554 | 0,001 | 109962 → 115089 |
| tmux klien baru | 6492 / 7216 | 552 / 1160 | 56 / 512 | 580 / 596 | 0 / 0 | 0,0 | 966 → 1148 |
| tmux server baru | 4656 / 5184 | 1154 / 1549 | 780 / 1032 | 420 / 424 | 0 / 0 | 0,356 | 1374 → 1582 |
| Pinfetch baru | 17120 / 21696 | 4924 / 9829 | 4372 / 8956 | 4568 / 4904 | 0 / 0 | 0,18 | 9381 → 9773 |
| TUI baru | 11696 / 17688 | 2674 / 8996 | 2240 / 8232 | 5988 / 6476 | 0 / 0 | 0,253 | 8548 → 8931 |
| Daemon baru | 19388 / 32764 | 3370 / 17069 | 2608 / 15992 | 13336 / 14304 | 0 / 0 | 0,0 | 16510 → 16987 |

Tiap versi mempertahankan identitas tujuh PID yang diukur. Zsh, Xvfb, bus privat, pengukur dan helper lain ikut dalam biaya cgroup saat berjalan di grup yang sama. CPU Ghostty didominasi rendering software. Grup uji awal diberi kuota 115% setelah sekitar sembilan menit. Grup baru memakai kuota itu sejak awal. Ada periode kedua sesi tumpang tindih dan tekanan swap pada keduanya. Perbandingan CPU Ghostty atau pemakaian total cgroup tidak mengisolasi efek perubahan panel.

Pemeriksaan silang lewat fungsi rollup Ramtop pada satu titik di sesi baru mencatat 191320 KiB PSS anonim Ghostty, 23669 KiB PSS file dan 19446 KiB PSS shmem. Di cgroup saat itu ada 379616 KiB anon, 41044 KiB file termasuk 32588 KiB shmem, serta 15456 KiB kernel termasuk 4904 KiB tabel halaman dan 5873 KiB slab yang bisa direklamasi. File bersih bisa direklamasi. Angka shmem tidak mengukur kebocoran. Ghostty memiliki empat pemetaan memfd tanpa FD DRM di Xvfb. Ramtop memiliki 12 pemetaan memfd dan dua FD DRM. Alokasi GPU fisik tidak dapat diatribusikan dari pengujian ini.

Sampel cgroup dari PID Ghostty menunjukkan memory.current 428776 / 442652 KiB awal dan 148928 / 463528 KiB baru, shmem 35216 / 35260 dan 31048 / 32624 KiB. Puncak lebih tinggi pada versi baru dan median dipengaruhi swap. Ghostty memakai 19 / 21 thread dan Ramtop 18 / 19 di kedua sesi. Panel, klien dan server tmux masing-masing satu thread. Daemon memakai empat thread.

Pada pengamatan grid terakhir menjelang penutupan, riwayat gulir kedua panel nol. Byte sel tambahan Pinfetch 2978040 awal dan 33626 baru. Untuk panel musik 61755 awal dan 11822 baru. PSS + SwapPss server tmux bertambah 2893 KiB awal dan 208 KiB baru sejak menit pertama. Teks sistem yang berubah masih dapat menambah sel. Tidak ada jaminan pertumbuhan nol untuk sesi tak terbatas.

Setelah penghentian sesi, semua PID yang diukur dan helper privat telah keluar. Di kedua versi, penghentian grup uji menyisakan satu nama soket tmux tanpa server dan direktori runtime privat sekitar 4 KiB. Direktori uji dibersihkan bersama cache benchmark. Tidak ada proses Pinfetch atau Sonora uji yang tertinggal.

### Regresi dan lifecycle

- Uji unit membandingkan keluaran sel maskot selama 120 tick pada tiga ukuran, termasuk saat sel menjadi kosong. Uji FFT memeriksa kesamaan nilai daya kumulatif stereo berlawanan fase. Cache diuji dengan piksel identik, waktu frame, ID baru, invalidasi isi, batas ukuran dan masa tenggang. Impor GIF diuji byte demi byte.
- Di Ghostty, tampilan sebelum dan sesudah diperiksa dengan gambar Ayame, jam, kucing dan panel musik. Tidak ada pengukuran FPS fisik. Kitty asli, terminal jarak jauh dan setiap kombinasi tema belum diuji di perangkat terpisah.
- Tiga kali menutup server tmux ketika shell konten menjalankan `sleep 30` menghentikan panel dan anak yang masih berjalan dalam 20 / 21 ms setelah perintah penutupan selesai. Tiga kali SIGKILL pada daemon offline dengan dua TUI menghasilkan satu pengganti dalam 374 / 499 ms. Pengamatan sampai daemon dan soket menghilang setelah menutup kedua klien 1245 / 1272 ms.
- Sesi lokal diuji dengan Spasi, Next, Previous, pencarian nama, antrean, playlist, lirik, metadata MPRIS, sampul, spektrum, dua klien, penutupan dan penyambungan ulang. Satu stream output terdeteksi. Jalur akun Spotify, login ulang, romanisasi langsung dari provider dan alih kendali GUI saat akun aktif belum diuji.
- Cakupan pengujian instalasi termasuk preferensi kustom, symlink launcher, integrasi Ladybird/Ramtop dan pembaruan program tanpa perubahan pada konfigurasi panel. Cabang perubahan tidak mengedit kode Ramtop.

## Reproduksi dan rollback

Sebanyak 44 tes unit dan pemulihan lulus. [Tes integrasi lokal](../tests/sonora_local_smoke.sh) dapat dijalankan dengan `tests/sonora_local_smoke.sh` di Linux dengan paket audio lokal, WirePlumber 0.5+, tmux, GDBus dan dbus-run-session. Skrip membuat direktori sementara, dua WAV, bus dan sink privat. Tes mencakup perintah Next lewat D-Bus, perpindahan lagu, spektrum, playlist, dua klien, sesi setelah tutup dan pembersihan. Log tmux bisa memuat kegagalan aktivasi systemd di bus privat yang tidak menjalankan systemd. Hasil dinilai dari pemeriksaan panel, stream dan soket.

Jalankan dari akar repo. Contoh ini memakai dua home uji. `git worktree` hanya diperlukan untuk membandingkan baseline dengan checkout sekarang.

```sh
work=$(mktemp -d)
git worktree add --detach "$work/baseline" 2161f8d
"$work/baseline/restore.py" --home "$work/old" --only pinfetch sonora
./restore.py --home "$work/new" --only pinfetch sonora
python3 -m unittest discover -s tests
OPENBLAS_NUM_THREADS=1 python3 tests/bench_panels.py "$work/old"
OPENBLAS_NUM_THREADS=1 python3 tests/bench_panels.py "$work/new"
python3 tests/bench_tmux_grid.py "$work/old"
python3 tests/bench_tmux_grid.py "$work/new"
git worktree remove "$work/baseline"
rm -r -- "$work/old" "$work/new"
rmdir "$work"
```

Untuk pembaruan lokal, tutup panel dan gunakan `./restore.py --only pinfetch sonora --runtime-only`. Jalankan tanpa flag ini untuk pemasangan lengkap di home baru. Installer mencetak lokasi salinan program yang diganti di `~/.local/state/backup/before-restore-*`.

Untuk kembali, jeda musik lokal dan tutup semua panel. Tunggu dua detik. Pilih direktori backup dari instalasi yang hendak dibatalkan dan salin kembali isi direktori itu ke home dengan `cp -a "$backup/." "$HOME/"` setelah memeriksa daftarnya. Jika beberapa pembaruan dilakukan, pulihkan dari yang terbaru ke yang tertua. Modul baru yang tidak ada dalam backup tidak diimpor oleh versi lama. Untuk menghapus cache gambar, tutup semua panel lalu hapus hanya subdirektori `pinfetch/icat-v1` di direktori cache pengguna. Buka tab baru. Tidak ada database musik yang harus dimigrasi.

Untuk rollback kode di checkout bersama, gunakan `git revert` terhadap commit terkait dari yang terbaru ke terlama lewat branch baru. Jangan mereset riwayat bersama. Untuk rollback audio lokal saja, cukup jalankan `spotify-panel` tanpa `--local` setelah sesi lokal berhenti.
