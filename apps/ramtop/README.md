# Ramtop

[English](#english) · [Bahasa Indonesia](#bahasa-indonesia)

## English

Ramtop shows system RAM usage and ranks the five largest apps in your account by proportional set size (PSS). PSS divides shared memory among the processes that use it.

Install the [GTK and Cairo packages](../../REQUIREMENTS.md#ramtop), close any running copy of Ramtop, then run these commands from the repository root.

```sh
./restore.py --only ramtop
ramtop
```

On Linux x86-64 with glibc 2.36 or newer, the installer selects the bundled Rust executable. Other Linux systems use the Python version. Run setup inside GNOME to register `Ctrl+Alt+M`. If the shortcut is taken, assign another one to `~/.local/bin/ramtop`.

### Find the processes using anonymous memory

1. Open **Memory Inspector → RAM fisik → Anonim**. Select the chart slice or its label. You can also focus the label with `Tab` and press `Enter`.
2. Check how many process IDs (PIDs) Ramtop could read. In the [example below](#bahasa-indonesia), Linux reports 2.14 GiB of anonymous memory. The 162 readable PIDs out of 235 account for 1.93 GiB. The remaining 216.7 MiB cannot be attributed from this sample.
3. Use **Berikutnya** and **Sebelumnya** to page through the same sample. Press `F5` to refresh or `Esc` to return to the chart.

**RAM terpakai** subtracts available memory from total RAM. **Terisi** subtracts only free memory, so it also includes memory Linux can reclaim, such as some file cache. The **Proses**, **Swap & PSI**, and **Perangkat** tabs show process totals, swap and memory pressure, and device and tmpfs usage.

### Track an app over time

Click an app name in the popup to see total and anonymous PSS sampled about every 15 seconds. Select a PID and expand **Detail proses** to inspect its command line, cgroup, and memfd mappings. History holds up to 80 samples and resets when the process group changes or PSS readings are incomplete. A growth warning can also reflect an increasing workload.

Use `ramtop --ladybird` or `ramtop --alpacagpt` to check either app outside the top five. Save your work before clicking **×** on an app row and confirming **Hentikan** to send SIGTERM.

## Bahasa Indonesia

Si oren menampilkan pemakaian RAM sistem dan lima aplikasi dengan PSS terbesar di akunmu. PSS (*proportional set size*) membagi pemakaian halaman memori bersama secara proporsional di antara proses yang menggunakannya. Untuk mencari tahu proses mana yang memakai memori anonim, buka **Memory Inspector → RAM fisik → Anonim**. Klik segmen berwarna atau nama kategorinya.

| Pilih **Anonim** | Lihat proses dengan PSS anonim terbesar |
| --- | --- |
| [![Segmen Anonim disorot pada diagram RAM fisik](../../docs/previews/ramtop-memory.png)](../../docs/previews/ramtop-memory.png) | [![Kontribusi per PID, cakupan pengukuran dan sisa RAM anonim](../../docs/previews/ramtop-anonymous.png)](../../docs/previews/ramtop-anonymous.png) |

Pada contoh ini, Linux melaporkan **2,14 GiB** memori anonim. Ramtop dapat membaca **162 dari 235 PID** dengan total PSS anonim **1,93 GiB**. Dua proses `ladybird-render` ada di urutan teratas. Sisanya, **216,7 MiB**, belum bisa dikaitkan dengan PID yang terbaca.

### Mulai menggunakan Ramtop

Siapkan [paket GTK dan Cairo](../../REQUIREMENTS.md#ramtop). Untuk mencoba langsung dari akar repo di Linux x86-64 dengan glibc 2.36+, jalankan `./apps/ramtop/rust/ramtop`. Versi Python bisa dicoba dengan `./apps/ramtop/ramtop`.

Untuk memasang atau memperbarui Ramtop, tutup jendela lama lalu jalankan dari akar repo

```sh
./restore.py --only ramtop
ramtop
```

Saat dipasang dari sesi GNOME, installer mendaftarkan `Ctrl+Alt+M` untuk `~/.local/bin/ramtop` dan menghormati pintasan khusus yang sudah terdaftar. Jika tombolnya sudah dipakai, pilih kombinasi lain di pengaturan keyboard. Opsi `--home` hanya menyalin peluncur ke direktori uji. Untuk menyertakan katalog bantuan F1, pilih `./restore.py --only ramtop pintasan`.

Di Linux x86-64 dengan glibc 2.36+, installer memakai [Ramtop Rust](rust/) siap pakai. Versi ini menyimpan sprite kucing di cache dan memperbarui baris yang berubah. Untuk membangun ulang dengan rustc 1.93 dan pustaka pengembangan GTK 4, jalankan `apps/ramtop/rust/build.sh` dari akar repo lalu ulangi pemulihan.

Installer memakai [versi Python](ramtop) pada arsitektur lain atau glibc yang lebih lama. Untuk kembali ke versi Python secara manual, tutup Ramtop lalu jalankan `install -m755 apps/ramtop/ramtop ~/.local/bin/ramtop` dari akar repo.

| Kontrol | Fungsi |
|---|---|
| `Ctrl+Alt+M` di GNOME atau `ramtop` di terminal | Buka popup RAM. |
| Seret kepala kucing | Pindahkan jendela. |
| **Memory Inspector** | Buka rincian RAM fisik, swap, tekanan memori, dan cakupan metrik proses. |
| Segmen atau baris kategori | Buka rincian. Untuk segmen tipis, pilih baris dengan `Tab` lalu tekan `Enter`. |
| Nama aplikasi | Buka detail aplikasi. Pilih PID dari daftar untuk melihat detail proses. |
| `F5` | Perbarui tampilan aktif saat tidak ada konfirmasi atau proses penghentian. |
| × di baris aplikasi | Pilih **Hentikan** untuk mengirim SIGTERM ke proses aplikasi yang dipilih. Simpan pekerjaan dulu. |
| `Esc` | Kembali dari rincian kategori ke diagram, tutup inspector, batalkan konfirmasi, atau tutup popup. |
| Pita di telinga | Tutup Ramtop. |

Ramtop menampilkan **AlpacaGPT** dan **Ladybird** secara terpisah. Setiap baris menjumlahkan PSS antarmuka, renderer, dan proses pendukung milik aplikasi tersebut. Ramtop mengenali profil khusus `alpacagpt/profile` dari argumen `--profile-path` pada proses utama. Mode `alpacagpt --native` tetap dihitung sebagai AlpacaGPT.

Untuk melihat total PSS dan jumlah proses meski aplikasi tidak masuk lima besar, jalankan `ramtop --alpacagpt` atau `ramtop --ladybird`. Tombol × meminta konfirmasi sebelum mengirim SIGTERM hanya ke proses utama dalam kelompok yang dipilih. Untuk melepas satu tab, gunakan [hibernasi di Ladybird](../ladybird/#ramtop-dan-hibernasi-tab).

### Membaca Memory Inspector

Pada gambar di atas, **RAM terpakai** sebesar **3,86 GiB**, sedangkan angka **Terisi** di tengah diagram mencapai **6,43 GiB**. Terisi mencakup semua RAM selain yang bebas. Sebagian RAM itu, misalnya cache file, masih bisa digunakan kembali oleh Linux saat aplikasi membutuhkan ruang. Karena itu, lihat **Tersedia** untuk memperkirakan berapa banyak RAM yang masih bisa dipakai.

Diagram dan rincian kategori memakai sampel yang sama. Berpindah kategori atau halaman tidak memindai ulang `/proc`. Tekan `F5` atau klik tombol panah melingkar untuk mengambil sampel baru sambil mempertahankan kategori aktif.

| Kategori | Data per proses | Batas pengukuran |
| --- | --- | --- |
| **Anonim** | `Pss_Anon` | Halaman anonim, termasuk heap dan stack, dibagi sesuai porsi tiap proses. |
| **Cache file ≈** | `Pss_File` | Cache yang tidak lagi dipetakan ke proses bisa tetap ada di RAM. |
| **Memori bersama** | `Pss_Shmem` | Sebagian halaman tmpfs atau memfd bisa berada di RAM tanpa dipetakan ke proses. |
| **Kernel** | `VmPTE` | Hanya tabel halaman. Slab dan stack kernel tidak dibagi ke PID. |
| **Buffers**, **Belum terhitung ≈**, **Bebas** | Tidak ada | Linux melaporkan buffers secara global, selisih belum terhitung tidak punya pemilik yang pasti, dan RAM bebas tidak dipakai proses. |

Batang di panel atas menunjukkan porsi kategori yang bisa ditelusuri. Di daftar, setiap batang dibandingkan dengan proses terbesar dalam kategori itu. Gunakan **Berikutnya** untuk melihat sepuluh proses selanjutnya atau **RAM fisik** untuk kembali ke diagram.

Ramtop membaca PSS dari `/proc/PID/smaps_rollup` dan ukuran tabel halaman dari `/proc/PID/status`. Cakupan menghitung semua PID dengan nilai terbaca, termasuk nol. Daftar hanya menampilkan nilai positif. Izin akses, proses yang keluar, pembulatan, dan perbedaan waktu pengambilan sampel dapat menyebabkan selisih. Angka per proses menjelaskan sebagian dari total sistem dan tidak ditambahkan lagi ke diagram.

#### Tab dan perhitungan

| Tab | Yang bisa dilihat |
|---|---|
| **RAM fisik** | Diagram cincin membagi total RAM, termasuk bagian yang bebas. Arahkan penunjuk ke nama kategori untuk melihat artinya. Buka **Rincian kernel** atau **Cara membaca angka** untuk menelusuri perhitungannya. |
| **Proses** | Bandingkan panjang batang RSS, PSS, USS, dan swap. Kolom kanan menunjukkan berapa proses yang bisa dibaca dari seluruh proses yang terlihat. |
| **Swap & PSI** | Periksa kapasitas swap dan waktu tunggu memori selama 10, 60, dan 300 detik terakhir. Buka **Rincian swap** untuk melihat perangkatnya. |
| **Perangkat** | Lihat data GPU dan buffer yang disediakan driver, lalu periksa alokasi tiap filesystem tmpfs. |

- **RAM terpakai** adalah `MemTotal − MemAvailable`. Rincian RAM fisik memakai `MemTotal − MemFree` dan menghitung halaman anonim, `Shmem`, cache file setelah dikurangi `Shmem`, buffers, serta subtotal kernel yang terukur. Selisih adalah estimasi RAM yang belum terhitung. Counter kernel yang berubah selama pembacaan bisa menghasilkan selisih negatif. [Dokumentasi procfs](https://docs.kernel.org/filesystems/proc.html#meminfo)
- **Tmpfs dan memfd** masuk ke penghitung `Shmem` bersama alokasi memori bersama lainnya. Alokasi filesystem tmpfs yang terlihat bisa mencakup halaman terswap. Detail PID menampilkan jumlah pemetaan memfd yang terlihat. Kernel tidak menyediakan total RAM sistem terpisah untuk memfd atau tmpfs.
- **RSS, PSS, USS, dan swap** dilaporkan dengan jumlah proses yang menyediakan masing-masing counter. RSS dapat menghitung halaman bersama berulang kali, sedangkan PSS dan Swap PSS membagi halaman secara proporsional. USS dihitung dari halaman privat bersih dan kotor. Metrik proses dapat beririsan dengan kategori RAM fisik. Izin procfs dan proses yang keluar saat dibaca dapat mengurangi cakupan. [Dokumentasi procfs](https://docs.kernel.org/filesystems/proc.html)
- **Cgroup v2, PSI, dan GPU** memberi konteks tambahan. Scope cgroup dapat memuat proses dari aplikasi lain. PSI melaporkan waktu stall karena tekanan memori. Counter GPU dan ukuran DMA-BUF bergantung pada driver serta konfigurasi kernel. Untuk swap zram, Ramtop menampilkan data asli, ukuran kompresi, dan RAM perangkat beserta overhead. [Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html) · [PSI](https://docs.kernel.org/accounting/psi.html) · [zram](https://docs.kernel.org/admin-guide/blockdev/zram.html)

### Membaca detail aplikasi

| Memory Inspector dalam tema gelap | Riwayat dan komposisi memori aplikasi |
| --- | --- |
| [![Diagram RAM fisik dalam tema gelap](../../docs/previews/ramtop-memory-dark.png)](../../docs/previews/ramtop-memory-dark.png) | [![Grafik riwayat PSS total dan anonim serta metrik proses aplikasi](../../docs/previews/ramtop-history.png)](../../docs/previews/ramtop-history.png) |

Klik nama aplikasi di popup untuk melihat grafik PSS total dan anonim. Setiap grafik memakai skala dari nilai terendah hingga tertinggi pada seri itu. Pilih PID dari menu pohon proses, lalu buka **Detail proses** untuk melihat executable, command line, cgroup, dan pemetaan memfd.

Ramtop mengambil sampel sekitar setiap 15 detik selama detail terbuka. CPU dihitung dari selisih waktu CPU antar-sampel, dengan 100% setara satu inti logis. Riwayat menyimpan sampai 80 sampel di RAM untuk sesi detail tersebut dan mulai ulang jika keanggotaan proses berubah atau data PSS menjadi tidak lengkap.

**Indikasi kebocoran** bisa muncul setelah setidaknya dua menit dan sembilan sampel lengkap. Ramtop memeriksa dua hal pada sembilan sampel terakhir.

- PSS anonim naik pada sedikitnya enam dari delapan interval.
- Kenaikan bersih mencapai ambang yang lebih besar antara 16 MiB dan 10% dari nilai awal.

Beban kerja yang bertambah juga bisa memicu pola ini. Coba amati lagi saat beban aplikasi stabil.
