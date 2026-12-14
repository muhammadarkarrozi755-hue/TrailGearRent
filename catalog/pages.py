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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod "
            "tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, "
            "quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat."
        ),
        "sections": [
            {
                "heading": "1. Pilih Peralatan & Jadwal Sewa",
                "paragraphs": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Integer nec odio. "
                    "Praesent libero. Sed cursus ante dapibus diam. Sed nisi. Nulla quis sem at "
                    "nibh elementum imperdiet.",
                ],
                "bullets": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
                    "Curabitur sodales ligula in libero, sed dignissim lacinia nunc.",
                    "Fusce nec tellus sed augue semper porta mauris massa.",
                ],
            },
            {
                "heading": "2. Checkout & Pembayaran",
                "paragraphs": [
                    "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore "
                    "eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, "
                    "sunt in culpa qui officia deserunt mollit anim id est laborum.",
                ],
                "bullets": [],
            },
            {
                "heading": "3. Pengambilan Alat di Toko",
                "paragraphs": [
                    "Vestibulum lacinia arcu eget nulla. Class aptent taciti sociosqu ad litora "
                    "torquent per conubia nostra, per inceptos himenaeos. Curabitur tortor "
                    "pellentesque nibh aenean quam.",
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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Mauris ipsum nulla "
            "metus metus, ullamcorper vel, tincidunt sed, euismod in, nibh. Quisque volutpat "
            "condimentum velit."
        ),
        "sections": [
            {
                "heading": "1. Registrasi Akun Online",
                "paragraphs": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Nam nec ante. Sed "
                    "lacinia, urna non tincidunt mattis, tortor neque adipiscing diam, a cursus "
                    "ipsum ante quis turpis.",
                ],
                "bullets": [
                    "Nulla facilisi integer lacinia sollicitudin massa.",
                    "Cras metus sed aliquet risus a tortor.",
                    "Integer id quam morbi mi quisque nisl felis.",
                ],
            },
            {
                "heading": "2. Keuntungan Member TrailGear",
                "paragraphs": [
                    "Sed non quam in vel mi sit amet augue congue elementum. Morbi in ipsum sit "
                    "amet pede facilisis laoreet. Donec lacus nunc, viverra nec, blandit vel, "
                    "egestas et, augue.",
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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Vestibulum ante ipsum "
            "primis in faucibus orci luctus et ultrices posuere cubilia curae; Morbi lacinia "
            "molestie dui."
        ),
        "sections": [
            {
                "heading": "1. Jadwal & Batas Pengembalian",
                "paragraphs": [
                    "Praesent blandit dolor. Sed non quam. In vel mi sit amet augue congue "
                    "elementum. Morbi in ipsum sit amet pede facilisis laoreet.",
                ],
                "bullets": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
                    "Ut fringilla suspendisse potenti nunc feugiat mi a tellus.",
                    "Proin quam etiam ultrices suspendisse in justo eu magna luctus.",
                ],
            },
            {
                "heading": "2. Pemeriksaan Kondisi Peralatan",
                "paragraphs": [
                    "Sed lectus integer euismod lacus luctus magna. Quisque cursus, metus vitae "
                    "pharetra auctor, sem massa mattis sem, at interdum magna augue eget diam.",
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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Aenean quam in "
            "scelerisque sem at dolor. Maecenas mattis sed convallis tristique sem."
        ),
        "sections": [
            {
                "heading": "1. Ketentuan Umum & Jaminan",
                "paragraphs": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Proin ut ligula "
                    "vel nunc egestas porttitor. Morbi lectus risus, iaculis vel, suscipit quis, "
                    "luctus non, massa.",
                ],
                "bullets": [
                    "Fusce ac turpis quis ligula lacinia aliquet.",
                    "Mauris ipsum nulla metus metus, ullamcorper vel, tincidunt sed.",
                    "Quisque volutpat condimentum velit class aptent taciti sociosqu.",
                ],
            },
            {
                "heading": "2. Keterlambatan & Kerusakan Alat",
                "paragraphs": [
                    "Nam nec ante. Sed lacinia, urna non tincidunt mattis, tortor neque "
                    "adipiscing diam, a cursus ipsum ante quis turpis. Nulla facilisi.",
                ],
                "bullets": [],
            },
            {
                "heading": "3. Pembatalan Pesanan",
                "paragraphs": [
                    "Integer lacinia sollicitudin massa. Cras metus. Sed aliquet risus a tortor. "
                    "Integer id quam. Morbi mi. Quisque nisl felis, venenatis tristique.",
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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor "
            "incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud "
            "exercitation ullamco laboris."
        ),
        "sections": [
            {
                "heading": "Cerita TrailGear Rent",
                "paragraphs": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Curabitur sodales "
                    "ligula in libero. Sed dignissim lacinia nunc. Curabitur tortor pellentesque "
                    "nibh aenean quam in scelerisque sem at dolor.",
                    "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore "
                    "eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident.",
                ],
                "bullets": [],
            },
            {
                "heading": "Komitmen Kualitas & Perawatan Gear",
                "paragraphs": [
                    "Vestibulum lacinia arcu eget nulla. Class aptent taciti sociosqu ad litora "
                    "torquent per conubia nostra, per inceptos himenaeos.",
                ],
                "bullets": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit.",
                    "Integer nec odio praesent libero sed cursus ante dapibus diam.",
                    "Sed nisi nulla quis sem at nibh elementum imperdiet.",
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
            "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Butuh bantuan memilih "
            "gear camping, konfirmasi pesanan, atau reset password akun? Hubungi kami langsung "
            "melalui WhatsApp maupun alamat toko resmi di bawah ini."
        ),
        "sections": [
            {
                "heading": "Informasi Kunjungan Toko",
                "paragraphs": [
                    "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Ut enim ad minim "
                    "veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea "
                    "commodo consequat.",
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
