"""Legal and safety pages: Terms, Privacy, the advertisers' Privacy Policy and the Safety Center share one template (templates/legal/page.html)."""
from django.shortcuts import render
from django.utils.translation import gettext_lazy as _
from . import christian_marriage as cm, legal


def terms(request):
    return render(request, "legal/page.html", {
        "sections": legal.TERMS, "effective": legal.TERMS_EFFECTIVE, "icon": "doc", "here": "terms",
        "title": _("Terms and Conditions of Use"),
        "lead": _("The rules that keep Sakinah safe, respectful and true to its purpose: helping people find a spouse with sincere intentions."),
        "note": _("By registering, signing in or using Sakinah you agree to these terms. Please read them carefully."),
        "closing": _("A platform dedicated to meaningful matrimonial connections, trust, respect and family values."), "closing2": ""})


def privacy(request):
    return render(request, "legal/page.html", {
        "sections": legal.PRIVACY, "effective": legal.PRIVACY_EFFECTIVE, "icon": "shield-c", "here": "privacy",
        "title": _("Privacy Policy"),
        "lead": _("How Sakinah collects, uses, protects and shares your personal information, and the rights you have over it."),
        "note": _("Matrimonial information is personal. We collect only what we need, never sell it, and protect it under Tanzania's Personal Data Protection Act, 2022."),
        "closing": _("Your privacy, dignity and trust matter to us."), "closing2": _("Meaningful Connections. Marriage. Family. Trust.")})


def advertiser_privacy(request):
    return render(request, "legal/page.html", {
        "sections": legal.ADVERTISER_PRIVACY, "effective": legal.ADVERTISER_PRIVACY_EFFECTIVE, "icon": "shield-c", "here": "ad_privacy",
        "eyebrow": _("Advertisers"), "title": _("Privacy Policy for Advertisers"),
        "lead": _("How Sakinah collects, uses, protects and shares the information of advertisers, business owners and agencies, and the rights you have over it."),
        "note": _("Information you submit for an advert may be shown publicly. Confidential verification documents and private payment credentials are not published."),
        "closing": _("Your privacy and trust matter to us."), "closing2": ""})


def safety(request):
    return render(request, "legal/page.html", {
        "sections": legal.SAFETY, "effective": legal.SAFETY_EFFECTIVE, "icon": "shield", "here": "safety", "eyebrow": _("Safety Center"),
        "title": _("Your Safety. Your Privacy. Your Dignity."),
        "lead": _("Guidance on spotting suspicious behaviour, protecting your personal information, preventing fraud and reporting inappropriate conduct."),
        "note": _("Welcome to the Sakinah Safety Center. Your safety and well-being are important to us: we are committed to a respectful, secure and trustworthy place for adults seeking a spouse."),
        "closing": _("Building Trust. Protecting Dignity. Supporting Meaningful Marriages."), "closing2": ""})


def christian_marriage(request):
    """The client's Christian marriage guidelines, written in Kiswahili (templates/christian_marriage.html); the page around it follows the visitor's language."""
    return render(request, "christian_marriage.html", {"cm": cm})


def about(request):
    return render(request, "about.html")
