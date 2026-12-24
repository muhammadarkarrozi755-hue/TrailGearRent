"""Definisi konten 6 halaman informasi, tentang, dan layanan bantuan TrailGear Rent."""

INFO_PAGES = {
    "cara-sewa": {
        "slug": "cara-sewa",
        "url_name": "catalog:page_cara_sewa",
        "group": "Informasi",
        "title": "Cara Sewa",
        "subtitle": "Panduan alur penyewaan perlengkapan outdoor di TrailGear Rent.",
        "is_contact": False,
        "intro": (
            "Sewa alat di TrailGear Rent bisa dipesan dari rumah, lalu diambil di toko kami "
            "di Cilacap. Ikuti tiga langkah di bawah ini. Pastikan Anda sudah punya akun "
            "member dan membawa KTP asli saat mengambil alat."
        ),
        "sections": [
            {
                "heading": "1. Pilih Peralatan & Jadwal Sewa",
                "paragraphs": [
                    "Buka halaman Katalog, cari alat yang Anda butuhkan, lalu cek stok yang "
                    "tersedia. Tentukan jumlah unit dan lama sewa, kemudian tambahkan ke "
                    "keranjang. Biaya sewa dihitung dari harga per hari × jumlah hari × jumlah unit.",
                ],
                "bullets": [
                    "Stok di katalog diperbarui langsung, jadi yang tampil adalah stok yang benar-benar siap sewa.",
                    "Tentukan tanggal ambil dan tanggal kembali. Tanggal kembali menjadi batas pengembalian.",
                    "Masih bingung memilih alat? Tekan tombol \"Tanya via WhatsApp\" di halaman produk.",
                ],
            },
            {
                "heading": "2. Checkout & Pembayaran",
                "paragraphs": [
                    "Di halaman checkout, isi nama lengkap, nomor WhatsApp, dan NIK KTP. Pilih "
                    "metode pembayaran: transfer BCA, Mandiri, BNI, QRIS, atau tunai di toko. "
                    "Total yang dibayar hanya biaya sewa, tanpa deposit uang.",
                    "Kalau membayar lewat transfer, cantumkan kode booking di berita transfer, "
                    "lalu unggah bukti pembayaran (JPG, PNG, WEBP, atau PDF, maksimal 5 MB) di "
                    "halaman detail pesanan. Kasir akan memeriksa bukti tersebut, lalu status "
                    "pesanan berubah dari Menunggu Pembayaran menjadi Dikonfirmasi.",
                ],
                "bullets": [],
            },
            {
                "heading": "3. Pengambilan Alat di Toko",
                "paragraphs": [
                    "Datang ke toko pada tanggal ambil dan tunjukkan kode booking. Bawa KTP asli: "
                    "KTP ini menjadi jaminan sewa dan kami simpan selama alat dipinjam. Periksa "
                    "kelengkapan alat bersama kasir sebelum dibawa pulang. Setelah serah terima, "
                    "status pesanan menjadi Berjalan (Diambil).",
                ],
                "bullets": [],
            },
        ],
    },
    "cara-jadi-member": {
        "slug": "cara-jadi-member",
        "url_name": "catalog:page_cara_jadi_member",
        "group": "Informasi",
        "title": "Cara Jadi Member",
        "subtitle": "Langkah pendaftaran akun member TrailGear Rent dan manfaatnya.",
        "is_contact": False,
        "intro": (
            "Untuk memesan alat, Anda perlu akun member. Pendaftarannya gratis, cukup "
            "beberapa menit, dan bisa langsung dipakai untuk sewa pertama Anda."
        ),
        "sections": [
            {
                "heading": "1. Registrasi Akun Online",
                "paragraphs": [
                    "Tekan menu Daftar, lalu isi nama depan, nama belakang, username, email, dan "
                    "nomor WhatsApp yang aktif. Buat password minimal 8 karakter yang tidak mudah "
                    "ditebak, lalu masuk dengan akun baru Anda.",
                ],
                "bullets": [
                    "Gunakan nomor WhatsApp aktif agar kasir bisa menghubungi Anda soal pesanan.",
                    "Demi keamanan, sistem meminta Anda mengganti password secara berkala.",
                    "Lupa password? Hubungi admin lewat WhatsApp dari halaman Masuk.",
                ],
            },
            {
                "heading": "2. Keuntungan Member TrailGear",
                "paragraphs": [
                    "Member bisa memesan alat secara online, menyimpan isi keranjang, mengunggah "
                    "bukti pembayaran, dan memantau status pesanan dari menu Pesanan Saya. Data "
                    "pribadi seperti NIK dan nomor telepon disimpan dalam bentuk terenkripsi dan "
                    "hanya dapat dibuka oleh staf yang berwenang.",
                ],
                "bullets": [],
            },
        ],
    },
    "cara-pengembalian": {
        "slug": "cara-pengembalian",
        "url_name": "catalog:page_cara_pengembalian",
        "group": "Informasi",
        "title": "Cara Pengembalian",
        "subtitle": "Ketentuan waktu, pemeriksaan fisik alat, dan prosedur pengembalian.",
        "is_contact": False,
        "intro": (
            "Kembalikan alat ke toko paling lambat pada tanggal kembali yang tertera di "
            "pesanan Anda. Kasir akan memeriksa kondisi alat, menghitung denda bila ada, "
            "lalu mengembalikan KTP Anda."
        ),
        "sections": [
            {
                "heading": "1. Jadwal & Batas Pengembalian",
                "paragraphs": [
                    "Alat dikembalikan langsung ke toko selama jam operasional (setiap hari, "
                    "09:00 sampai 20:00 WIB). Keterlambatan dihitung per hari dari tanggal "
                    "kembali yang direncanakan.",
                ],
                "bullets": [
                    "Denda keterlambatan Rp 10.000 per hari.",
                    "Ingin memperpanjang sewa? Hubungi admin lewat WhatsApp sebelum tanggal kembali.",
                    "Bersihkan alat dari tanah dan sampah sebelum dikembalikan.",
                ],
            },
            {
                "heading": "2. Pemeriksaan Kondisi Peralatan",
                "paragraphs": [
                    "Kasir memeriksa setiap alat dan mencatat kondisinya: baik, kotor, rusak "
                    "ringan, rusak berat, atau hilang. Biaya kerusakan atau kehilangan ditetapkan "
                    "per item sesuai hasil pemeriksaan dan ditambahkan ke total denda.",
                    "Setelah semua denda lunas, status pesanan menjadi Selesai (Dikembalikan) "
                    "dan KTP asli Anda dikembalikan.",
                ],
                "bullets": [],
            },
        ],
    },
    "syarat-dan-ketentuan": {
        "slug": "syarat-dan-ketentuan",
        "url_name": "catalog:page_syarat_ketentuan",
        "group": "Informasi",
        "title": "Syarat dan Ketentuan",
        "subtitle": "Aturan penyewaan, jaminan identitas, serta tanggung jawab penyewa.",
        "is_contact": False,
        "intro": (
            "Dengan memesan alat di TrailGear Rent, Anda menyetujui ketentuan berikut. "
            "Mohon dibaca sebelum checkout."
        ),
        "sections": [
            {
                "heading": "1. Ketentuan Umum & Jaminan",
                "paragraphs": [
                    "Penyewa wajib memiliki akun member dan mengisi data diri yang benar. "
                    "Jaminan sewa berupa KTP asli milik penyewa sendiri, yang diserahkan saat "
                    "pengambilan alat dan dikembalikan setelah pesanan selesai.",
                ],
                "bullets": [
                    "Nama dan NIK di pesanan harus sama dengan KTP yang diserahkan.",
                    "Alat hanya boleh dipakai oleh penyewa dan rombongannya, tidak boleh disewakan ulang.",
                    "Penyewa bertanggung jawab penuh atas alat sejak diambil hingga dikembalikan.",
                ],
            },
            {
                "heading": "2. Keterlambatan & Kerusakan Alat",
                "paragraphs": [
                    "Keterlambatan dikenakan denda Rp 10.000 per hari. Kerusakan atau kehilangan "
                    "alat dikenakan biaya sesuai hasil pemeriksaan kasir. Alat yang rusak berat "
                    "atau hilang tidak lagi tersedia untuk disewa sampai diganti atau diperbaiki. "
                    "Seluruh denda wajib dilunasi sebelum KTP dikembalikan.",
                ],
                "bullets": [],
            },
            {
                "heading": "3. Pembatalan Pesanan",
                "paragraphs": [
                    "Anda dapat membatalkan pesanan sendiri dari menu Pesanan Saya selama "
                    "statusnya masih Menunggu Pembayaran. Jika pesanan sudah Dikonfirmasi, "
                    "pembatalan hanya bisa dilakukan oleh staf, jadi hubungi admin lewat "
                    "WhatsApp. Pesanan yang alatnya sudah diambil tidak dapat dibatalkan.",
                ],
                "bullets": [],
            },
        ],
    },
    "tentang-kami": {
        "slug": "tentang-kami",
        "url_name": "catalog:page_tentang_kami",
        "group": "Tentang TrailGear",
        "title": "Tentang Kami",
        "subtitle": "Mengenal lebih dekat TrailGear Rent sebagai partner petualangan Anda.",
        "is_contact": False,
        "intro": (
            "TrailGear Rent adalah tempat sewa perlengkapan camping dan pendakian di Cilacap "
            "yang melayani wilayah Cilacap dan Banyumas. Kami ingin naik gunung dan berkemah "
            "terasa terjangkau, tanpa harus membeli alat yang mahal."
        ),
        "sections": [
            {
                "heading": "Cerita TrailGear Rent",
                "paragraphs": [
                    "Banyak pendaki pemula batal berangkat karena harga tenda, carrier, dan "
                    "sleeping bag yang tinggi. TrailGear Rent hadir agar siapa pun bisa "
                    "menyewa alat yang layak pakai dengan harga harian yang jelas.",
                    "Semua proses dibuat mudah: pilih alat dan bayar secara online, lalu ambil "
                    "di toko. Stok yang tampil di katalog adalah stok yang benar-benar siap "
                    "disewa.",
                ],
                "bullets": [],
            },
            {
                "heading": "Komitmen Kualitas & Perawatan Gear",
                "paragraphs": [
                    "Setiap alat diperiksa saat diserahkan dan saat dikembalikan. Alat yang "
                    "kotor dibersihkan dan alat yang rusak diperbaiki sebelum disewakan lagi.",
                ],
                "bullets": [
                    "Pemeriksaan kondisi alat di setiap serah terima dan pengembalian.",
                    "Harga sewa per hari yang transparan, tanpa deposit uang.",
                    "Data pribadi penyewa disimpan terenkripsi dan dijaga kerahasiaannya.",
                ],
            },
        ],
    },
    "kontak": {
        "slug": "kontak",
        "url_name": "catalog:page_kontak",
        "group": "Layanan Bantuan",
        "title": "Kontak Kami",
        "subtitle": "Hubungi tim TrailGear Rent lewat WhatsApp, email, atau kunjungi toko kami di Cilacap.",
        "is_contact": True,
        "intro": (
            "Butuh bantuan memilih gear camping, konfirmasi pesanan, perpanjangan sewa, atau "
            "reset password akun? Hubungi kami langsung lewat WhatsApp, atau datang ke toko "
            "di alamat di bawah ini."
        ),
        "sections": [
            {
                "heading": "Informasi Kunjungan Toko",
                "paragraphs": [
                    "Toko buka setiap hari pukul 09:00 sampai 20:00 WIB untuk pengambilan dan "
                    "pengembalian alat. Siapkan kode booking dan KTP asli agar proses di kasir "
                    "lebih cepat. Pertanyaan lewat WhatsApp dibalas selama jam operasional.",
                ],
                "bullets": [],
            },
        ],
    },
}

INFO_PAGE_GROUPS = [
    {
        "label": "Informasi",
        "keys": [
            "cara-sewa",
            "cara-jadi-member",
            "cara-pengembalian",
            "syarat-dan-ketentuan",
        ],
    },
    {
        "label": "Tentang TrailGear",
        "keys": ["tentang-kami"],
    },
    {
        "label": "Layanan Bantuan",
        "keys": ["kontak"],
    },
]
