"""Default categories and brands for a computer / office-equipment shop.

Categories are stored as "عربي / English", brands as "English / عربي".
Add more freely: anything typed in the app is saved too.
"""

CATEGORIES = [  # (arabic, english)
    # computers
    ("لابتوب", "Laptops"), ("كمبيوتر مكتبي", "Desktop PCs"), ("أجهزة All-in-One", "All-in-One PCs"),
    ("تابلت", "Tablets"), ("سيرفرات", "Servers"), ("شاشات", "Monitors"),
    # components
    ("بروسيسور", "Processors (CPU)"), ("كروت شاشة", "Graphics Cards (GPU)"), ("مازربورد", "Motherboards"),
    ("رامات", "RAM"), ("هارد HDD", "Hard Drives (HDD)"), ("SSD", "SSD"), ("باور سبلاي", "Power Supplies (PSU)"),
    ("كيسات", "PC Cases"), ("تبريد", "Cooling"), ("قطع غيار سيرفرات", "Server Parts"),
    # peripherals
    ("كيبورد", "Keyboards"), ("ماوس", "Mice"), ("سماعات", "Headsets & Speakers"), ("ميكروفون", "Microphones"),
    ("كاميرا ويب", "Webcams"), ("بروجكتور", "Projectors"),
    # printing & office machines
    ("طابعات", "Printers"), ("ماكينات تصوير", "Photocopiers"), ("سكانر", "Scanners"),
    ("أحبار وتونر", "Ink & Toner"), ("ماكينات عد الفلوس", "Money Counters"),
    ("كاشف عملات مزيفة", "Counterfeit Detectors"), ("ماكينات تقطيع الورق", "Paper Shredders"),
    ("ماكينات تغليف", "Laminators"), ("ماكينات تجليد", "Binding Machines"),
    # POS / retail
    ("قارئ باركود", "Barcode Scanners"), ("طابعات باركود وكاشير", "Label & Receipt Printers"),
    ("أنظمة كاشير POS", "POS Systems"), ("درج كاشير", "Cash Drawers"),
    # networking
    ("راوتر", "Routers"), ("سويتشات", "Switches"), ("أكسس بوينت", "Access Points"), ("كروت شبكة", "Network Cards"),
    ("فايروول", "Firewalls"), ("رفوف شبكات", "Network Racks"), ("كابلات", "Cables"),
    # storage & power
    ("هارد خارجي", "External Drives"), ("فلاشات وميموري كارد", "USB & Memory Cards"), ("أجهزة NAS", "NAS Storage"),
    ("UPS", "UPS"), ("بطاريات UPS", "UPS Batteries"),
    # security & attendance
    ("كاميرات مراقبة", "CCTV Cameras"), ("أجهزة تسجيل DVR/NVR", "DVR / NVR"), ("أجهزة بصمة", "Attendance Devices"),
    # misc
    ("شنط", "Bags"), ("اكسسوارات", "Accessories"), ("سوفتوير", "Software"), ("صيانة", "Services & Repair"),
]

BRANDS = [  # (english, arabic)
    # computers & servers
    ("Dell", "ديل"), ("HP", "اتش بي"), ("HPE", "اتش بي إنتربرايز"), ("Lenovo", "لينوفو"), ("Asus", "أسوس"),
    ("Acer", "أيسر"), ("MSI", "إم إس آي"), ("Apple", "أبل"), ("Samsung", "سامسونج"), ("Toshiba", "توشيبا"),
    ("Huawei", "هواوي"), ("Microsoft", "مايكروسوفت"), ("Supermicro", "سوبر مايكرو"), ("Fujitsu", "فوجيتسو"),
    ("IBM", "آي بي إم"), ("Xiaomi", "شاومي"),
    # components
    ("Intel", "إنتل"), ("AMD", "إيه إم دي"), ("NVIDIA", "إنفيديا"), ("Gigabyte", "جيجابايت"), ("ASRock", "أزروك"),
    ("Zotac", "زوتاك"), ("Palit", "باليت"), ("Sapphire", "سافاير"), ("PowerColor", "باور كولور"), ("EVGA", "إي في جي إيه"),
    ("Kingston", "كينجستون"), ("Corsair", "كورسير"), ("G.Skill", "جي سكيل"), ("Crucial", "كروشال"),
    ("Western Digital", "ويسترن ديجيتال"), ("Seagate", "سيجيت"), ("SanDisk", "سانديسك"), ("Transcend", "ترانسند"),
    ("ADATA", "إيه داتا"), ("Lexar", "ليكسار"), ("Team Group", "تيم جروب"), ("Cooler Master", "كولر ماستر"),
    ("Thermaltake", "ثيرمالتيك"), ("NZXT", "إن زد إكس تي"), ("DeepCool", "ديب كول"), ("be quiet!", "بي كوايت"),
    ("Arctic", "أركتك"), ("Lian Li", "ليان لي"),
    # peripherals & monitors
    ("Logitech", "لوجيتك"), ("Razer", "ريزر"), ("HyperX", "هايبر إكس"), ("SteelSeries", "ستيل سيريز"),
    ("Redragon", "ريدراجون"), ("A4Tech", "إيه فور تك"), ("Genius", "جينيس"), ("LG", "إل جي"), ("BenQ", "بنكيو"),
    ("ViewSonic", "فيوسونيك"), ("AOC", "إيه أو سي"), ("Philips", "فيليبس"), ("Anker", "أنكر"), ("Ugreen", "يوجرين"),
    ("Optoma", "أوبتوما"), ("Epson", "إبسون"),
    # printers & copiers
    ("Canon", "كانون"), ("Brother", "براذر"), ("Xerox", "زيروكس"), ("Ricoh", "ريكو"), ("Kyocera", "كيوسيرا"),
    ("Sharp", "شارب"), ("Konica Minolta", "كونيكا مينولتا"), ("Pantum", "بانتوم"),
    # money counters, shredders, office machines
    ("Glory", "جلوري"), ("Magner", "ماجنر"), ("Cassida", "كاسيدا"), ("Kisan", "كيسان"), ("Safescan", "سيف سكان"),
    ("Royal Sovereign", "رويال سوفرين"), ("Fellowes", "فيلوز"), ("HSM", "إتش إس إم"), ("Rexel", "ريكسل"),
    ("Kobra", "كوبرا"), ("Dahle", "داهلي"), ("Aurora", "أورورا"), ("GBC", "جي بي سي"),
    # POS & barcode
    ("Zebra", "زيبرا"), ("Honeywell", "هانيويل"), ("Xprinter", "إكس برنتر"), ("Datalogic", "داتالوجيك"),
    ("Sunmi", "صن مي"),
    # networking
    ("Cisco", "سيسكو"), ("TP-Link", "تي بي لينك"), ("D-Link", "دي لينك"), ("Ubiquiti", "يوبيكويتي"),
    ("MikroTik", "ميكروتك"), ("Aruba", "أروبا"), ("Juniper", "جونيبر"), ("Fortinet", "فورتينت"),
    ("Netgear", "نتجير"), ("Tenda", "تيندا"), ("Mercusys", "ميركوسيس"), ("Ruijie", "رويجي"),
    # storage, power, security
    ("Synology", "سينولوجي"), ("QNAP", "كيو ناب"), ("APC", "إيه بي سي"), ("Eaton", "إيتون"), ("Vertiv", "فيرتيف"),
    ("Hikvision", "هيكفيجن"), ("Dahua", "داهوا"), ("ZKTeco", "زد كيه تيكو"), ("Panasonic", "باناسونيك"),
]


def category_label(ar: str, en: str) -> str:
    return f"{ar} / {en}" if ar and en and ar != en else (ar or en)


def brand_label(en: str, ar: str) -> str:
    return f"{en} / {ar}" if ar and en and ar != en else (en or ar)


SEED_CATEGORIES = [category_label(a, e) for a, e in CATEGORIES]
SEED_BRANDS = [brand_label(e, a) for e, a in BRANDS]

# names used by the first version -> new bilingual names (for upgrading old databases)
RENAME_CATEGORIES = {a: category_label(a, e) for a, e in CATEGORIES}
RENAME_CATEGORIES["سويتش"] = category_label("سويتشات", "Switches")
RENAME_BRANDS = {e: brand_label(e, a) for e, a in BRANDS}
