"""The client's Christian marriage guidelines (templates/christian_marriage.html).

The msgids are English; the Kiswahili catalogue holds the client's own words unchanged, with ar/fr translations. Every string carries
the context "christian marriage" so common words (Love, Respect) keep their own translations elsewhere. Section numbers are the client's own."""
from django.utils.translation import pgettext_lazy


TITLE = pgettext_lazy("christian marriage", "Christian Guidelines on Marriage")
LEAD = pgettext_lazy("christian marriage", "A guide to preparing for, entering into and growing a Christian marriage on Biblical foundations.")

# (icon, name, text)
VALUES = [
    ("heart-f", pgettext_lazy("christian marriage", "Love"), pgettext_lazy("christian marriage", "Spouses should love each other sincerely (1 Corinthians 13:4–7).")),
    ("ring2", pgettext_lazy("christian marriage", "Faithfulness"), pgettext_lazy("christian marriage", "Avoiding adultery and staying faithful (Hebrews 13:4).")),
    ("people", pgettext_lazy("christian marriage", "Respect"), pgettext_lazy("christian marriage", "Husband and wife should respect each other (Ephesians 5:33).")),
    ("check-c", pgettext_lazy("christian marriage", "Forgiveness"), pgettext_lazy("christian marriage", "Forgiving and bearing with one another (Colossians 3:13).")),
    ("chat", pgettext_lazy("christian marriage", "Communication"), pgettext_lazy("christian marriage", "Solving challenges through wise conversation.")),
    ("home", pgettext_lazy("christian marriage", "Partnership"), pgettext_lazy("christian marriage", "Working together in raising children and growing the family.")),
    ("cross", pgettext_lazy("christian marriage", "Fear of God"), pgettext_lazy("christian marriage", "Making God the foundation of the marriage.")),
    ("shield-c", pgettext_lazy("christian marriage", "Responsibility"), pgettext_lazy("christian marriage", "Fulfilling family duties with love.")),
]

FOUNDATION_LABEL = pgettext_lazy("christian marriage", "The foundation of Christian marriage:")
FOUNDATION = pgettext_lazy("christian marriage", "“What therefore God hath joined together, let not man put asunder.”")
FOUNDATION_REF = pgettext_lazy("christian marriage", "— Matthew 19:6.")
MOTTO_LABEL = pgettext_lazy("christian marriage", "Motto:")
MOTTO = pgettext_lazy("christian marriage", "God First, Love Always, Faithfulness Forever.")
INTRO = pgettext_lazy("christian marriage", "Christian marriage is a holy covenant between a man and a woman before God, built on love, faithfulness, respect, patience and responsibility.")

# (number, title, items as (name or "", text), (reference label, reference) or None)
SECTIONS = [
    ("1", pgettext_lazy("christian marriage", "Foundations of Christian marriage"), [
        (pgettext_lazy("christian marriage", "Love"), pgettext_lazy("christian marriage", "Spouses should love each other sincerely. (1 Corinthians 13:4–7).")),
        (pgettext_lazy("christian marriage", "Faithfulness"), pgettext_lazy("christian marriage", "Avoiding adultery and being faithful in marriage. (Hebrews 13:4).")),
        (pgettext_lazy("christian marriage", "Respect"), pgettext_lazy("christian marriage", "Husband and wife should respect each other. (Ephesians 5:33).")),
        (pgettext_lazy("christian marriage", "Forgiveness"), pgettext_lazy("christian marriage", "Learning to forgive and resolve differences. (Colossians 3:13).")),
        (pgettext_lazy("christian marriage", "Partnership"), pgettext_lazy("christian marriage", "Making decisions together.")),
        (pgettext_lazy("christian marriage", "Fear of God"), pgettext_lazy("christian marriage", "Making God the foundation of the family.")),
    ], None),
    ("2", pgettext_lazy("christian marriage", "Guidance before marriage"), [
        ("", pgettext_lazy("christian marriage", "Getting to know each other with the intention of marriage.")),
        ("", pgettext_lazy("christian marriage", "Discussing faith and spiritual foundations.")),
        ("", pgettext_lazy("christian marriage", "Preparing for marriage with the counsel of church leaders.")),
        ("", pgettext_lazy("christian marriage", "Discussing children and their upbringing.")),
        ("", pgettext_lazy("christian marriage", "Discussing finances and spending.")),
        ("", pgettext_lazy("christian marriage", "Understanding each other's history and expectations.")),
        ("", pgettext_lazy("christian marriage", "Taking health tests voluntarily and openly.")),
        ("", pgettext_lazy("christian marriage", "Getting counselling before marriage.")),
    ], (pgettext_lazy("christian marriage", "Scripture:"), pgettext_lazy("christian marriage", "Genesis 2:24."))),
    ("4", pgettext_lazy("christian marriage", "Guidance for the wife"), [
        ("", pgettext_lazy("christian marriage", "Respecting her husband.")),
        ("", pgettext_lazy("christian marriage", "Being a faithful partner in the family.")),
        ("", pgettext_lazy("christian marriage", "Sharing in decisions.")),
        ("", pgettext_lazy("christian marriage", "Building peace and love at home.")),
        ("", pgettext_lazy("christian marriage", "Taking part in raising the children and growing the family.")),
        ("", pgettext_lazy("christian marriage", "Being wise in her conduct.")),
    ], (pgettext_lazy("christian marriage", "References:"), pgettext_lazy("christian marriage", "Proverbs 31:10–31; Ephesians 5:22–24; 1 Peter 3:1–4."))),
]
