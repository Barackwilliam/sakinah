"""The client's Christian marriage guidelines (templates/christian_marriage.html), word for word as the client wrote them in Kiswahili.

Not translated on purpose: every language shows this Kiswahili text, with a note in the visitor's language. Section numbers are the client's own."""

TITLE = "Miongozo ya Kikristo Kuhusu Ndoa"
LEAD = "Mwongozo wa maandalizi, kufunga na kuendeleza ndoa ya Kikristo kwa misingi ya Biblia."

# (icon, name, text)
VALUES = [
    ("heart-f", "Upendo", "Wanandoa wapendane kwa dhati (1 Wakorintho 13:4–7)."),
    ("ring2", "Uaminifu", "Kuepuka uzinzi na kuwa waaminifu (Waebrania 13:4)."),
    ("people", "Heshima", "Mume na mke waheshimiane (Waefeso 5:33)."),
    ("check-c", "Msamaha", "Kusameheana na kuvumiliana (Wakolosai 3:13)."),
    ("chat", "Mawasiliano", "Kutatua changamoto kwa mazungumzo ya hekima."),
    ("home", "Ushirikiano", "Kushirikiana katika malezi na maendeleo ya familia."),
    ("cross", "Kumcha Mungu", "Kumweka Mungu kuwa msingi wa ndoa."),
    ("shield-c", "Uwajibikaji", "Kutimiza majukumu ya kifamilia kwa upendo."),
]

FOUNDATION_LABEL = "Msingi wa ndoa ya Kikristo:"
FOUNDATION = "\u201cBasi aliowaunganisha Mungu, mwanadamu asiwatenganishe.\u201d"
FOUNDATION_REF = "\u2014 Mathayo 19:6."
MOTTO_LABEL = "Kauli mbiu:"
MOTTO = "Mungu Kwanza, Upendo Daima, Uaminifu Milele."

INTRO = ("Ndoa ya Kikristo ni agano takatifu kati ya mwanamume na mwanamke mbele za Mungu, linalojengwa katika upendo, "
         "uaminifu, heshima, uvumilivu na uwajibikaji.")

# (number, title, items as (name or "", text), (reference label, reference) or None)
SECTIONS = [
    ("1", "Misingi ya ndoa ya Kikristo", [
        ("Upendo", "Wanandoa wanapaswa kupendana kwa dhati. (1 Wakorintho 13:4–7)."),
        ("Uaminifu", "Kuepuka uzinzi na kuwa waaminifu katika ndoa. (Waebrania 13:4)."),
        ("Heshima", "Mume na mke waheshimiane. (Waefeso 5:33)."),
        ("Msamaha", "Kujifunza kusamehe na kutatua tofauti. (Wakolosai 3:13)."),
        ("Ushirikiano", "Kufanya maamuzi kwa pamoja."),
        ("Kumcha Mungu", "Kumweka Mungu kuwa msingi wa familia."),
    ], None),
    ("2", "Miongozo kabla ya ndoa", [
        ("", "Kufahamiana kwa nia ya ndoa."),
        ("", "Kujadili imani na misingi ya kiroho."),
        ("", "Kufanya maandalizi ya ndoa kwa ushauri wa viongozi wa kanisa."),
        ("", "Kujadili masuala ya watoto na malezi."),
        ("", "Kujadili uchumi na matumizi ya fedha."),
        ("", "Kufahamu historia na matarajio ya kila mmoja."),
        ("", "Kufanya vipimo vya afya kwa hiari na kwa uwazi."),
        ("", "Kupata ushauri nasaha kabla ya ndoa."),
    ], ("Andiko:", "Mwanzo 2:24.")),
    ("4", "Miongozo kwa mke", [
        ("", "Kumheshimu mume wake."),
        ("", "Kuwa mshirika mwaminifu katika familia."),
        ("", "Kushirikiana katika maamuzi."),
        ("", "Kujenga amani na upendo nyumbani."),
        ("", "Kushiriki malezi na maendeleo ya familia."),
        ("", "Kuwa na hekima katika mwenendo wake."),
    ], ("Marejeo:", "Mithali 31:10–31; Waefeso 5:22–24; 1 Petro 3:1–4.")),
]
