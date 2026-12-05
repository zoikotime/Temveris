"""Localization pack (§20).

Six launch locales: en-US, en-GB, es, fr, de, pt-BR.

The strings live in plain dicts keyed by (locale, key). The lookup is
locale-falls-back-to-base-language-falls-back-to-en-US so a missing
pt-BR key falls back to pt, then to en-US.

This module is *additive*: existing code paths that use hard-coded
English copy still work. Newer call sites can pass `locale=...` to
notifications.py / signup.py to render the localized string.
"""

from __future__ import annotations
from app.brand import BRAND_NAME

from typing import Dict, Optional


# Canonical locale set per spec §20.
LOCALES = ("en-US", "en-GB", "es", "fr", "de", "pt-BR")
DEFAULT_LOCALE = "en-US"


def _normalize(loc: Optional[str]) -> str:
    if not loc:
        return DEFAULT_LOCALE
    loc = loc.strip()
    # Direct match
    if loc in LOCALES:
        return loc
    # Case-normalized match
    for cand in LOCALES:
        if cand.lower() == loc.lower():
            return cand
    # Region-stripped fallback (e.g. "en-AU" -> "en-US")
    base = loc.split("-")[0].lower()
    for cand in LOCALES:
        if cand.lower().startswith(base + "-") or cand.lower() == base:
            return cand
    return DEFAULT_LOCALE


# ──────────────────────────────────────────────────────────────────────────
# String catalog. Keys are short, stable, and namespaced. Adding a new
# key only requires the en-US row — the lookup falls back so partial
# coverage is acceptable.
# ──────────────────────────────────────────────────────────────────────────
STRINGS: Dict[str, Dict[str, str]] = {

    # ── Signup error messages (§15) ─────────────────────────────────────
    "err.email_already_exists": {
        "en-US": "An account already exists for this email address.",
        "en-GB": "An account already exists for this email address.",
        "es":    "Ya existe una cuenta con esta dirección de correo.",
        "fr":    "Un compte existe déjà pour cette adresse e-mail.",
        "de":    "Für diese E-Mail-Adresse besteht bereits ein Konto.",
        "pt-BR": "Já existe uma conta com este endereço de e-mail.",
    },
    "err.disposable_email_blocked": {
        "en-US": "Disposable email addresses aren't allowed. Use a permanent inbox.",
        "en-GB": "Disposable email addresses aren't allowed. Use a permanent inbox.",
        "es":    "No se permiten correos desechables. Use una bandeja permanente.",
        "fr":    "Les adresses e-mail jetables ne sont pas autorisées.",
        "de":    "Wegwerf-E-Mail-Adressen sind nicht zulässig.",
        "pt-BR": "Endereços de e-mail descartáveis não são permitidos.",
    },
    "err.rate_limited": {
        "en-US": "Too many attempts. Please wait a moment and try again.",
        "en-GB": "Too many attempts. Please wait a moment and try again.",
        "es":    "Demasiados intentos. Espere un momento e inténtelo de nuevo.",
        "fr":    "Trop de tentatives. Veuillez patienter avant de réessayer.",
        "de":    "Zu viele Versuche. Bitte einen Moment warten und erneut versuchen.",
        "pt-BR": "Muitas tentativas. Aguarde um momento e tente novamente.",
    },
    "err.country_restricted": {
        "en-US": "We can't accept signups from this jurisdiction yet.",
        "en-GB": "We can't accept signups from this jurisdiction yet.",
        "es":    "Aún no aceptamos registros desde esta jurisdicción.",
        "fr":    "Nous n'acceptons pas encore d'inscriptions depuis cette juridiction.",
        "de":    "Anmeldungen aus dieser Region sind noch nicht möglich.",
        "pt-BR": "Ainda não aceitamos inscrições desta jurisdição.",
    },
    "err.manual_review_required": {
        "en-US": "Your account needs a quick review. We'll email you shortly.",
        "en-GB": "Your account needs a quick review. We'll email you shortly.",
        "es":    "Su cuenta requiere una revisión rápida. Le escribiremos pronto.",
        "fr":    "Votre compte nécessite une vérification rapide. Nous vous écrirons sous peu.",
        "de":    "Ihr Konto wird kurz geprüft. Wir melden uns per E-Mail.",
        "pt-BR": "Sua conta precisa de uma revisão rápida. Entraremos em contato em breve.",
    },
    "err.payment_declined": {
        "en-US": "Your payment was declined. Please try a different card.",
        "en-GB": "Your payment was declined. Please try a different card.",
        "es":    "Su pago fue rechazado. Intente con otra tarjeta.",
        "fr":    "Votre paiement a été refusé. Essayez une autre carte.",
        "de":    "Ihre Zahlung wurde abgelehnt. Versuchen Sie eine andere Karte.",
        "pt-BR": "Seu pagamento foi recusado. Tente outro cartão.",
    },

    # ── Email subjects + headings ───────────────────────────────────────
    "email.welcome.subject": {
        "en-US": f"Welcome to {BRAND_NAME} — verify your email",
        "en-GB": f"Welcome to {BRAND_NAME} — verify your email",
        "es":    f"Bienvenido a {BRAND_NAME} — verifique su correo",
        "fr":    f"Bienvenue sur {BRAND_NAME} — vérifiez votre e-mail",
        "de":    f"Willkommen bei {BRAND_NAME} — E-Mail bestätigen",
        "pt-BR": f"Bem-vindo ao {BRAND_NAME} — verifique seu e-mail",
    },
    "email.welcome.heading": {
        "en-US": f"Welcome to {BRAND_NAME}, {{first_name}}.",
        "en-GB": f"Welcome to {BRAND_NAME}, {{first_name}}.",
        "es":    f"Bienvenido a {BRAND_NAME}, {{first_name}}.",
        "fr":    f"Bienvenue sur {BRAND_NAME}, {{first_name}}.",
        "de":    f"Willkommen bei {BRAND_NAME}, {{first_name}}.",
        "pt-BR": f"Bem-vindo ao {BRAND_NAME}, {{first_name}}.",
    },
    "email.welcome.cta_verify": {
        "en-US": "Verify Email",
        "en-GB": "Verify Email",
        "es":    "Verificar correo",
        "fr":    "Vérifier l'e-mail",
        "de":    "E-Mail bestätigen",
        "pt-BR": "Verificar e-mail",
    },
    "email.welcome.cta_open": {
        "en-US": f"Open {BRAND_NAME}",
        "en-GB": f"Open {BRAND_NAME}",
        "es":    f"Abrir {BRAND_NAME}",
        "fr":    f"Ouvrir {BRAND_NAME}",
        "de":    f"{BRAND_NAME} öffnen",
        "pt-BR": f"Abrir {BRAND_NAME}",
    },
    "email.verify.subject": {
        "en-US": f"Verify your {BRAND_NAME} email",
        "en-GB": f"Verify your {BRAND_NAME} email",
        "es":    f"Verifique su correo de {BRAND_NAME}",
        "fr":    f"Vérifiez votre e-mail {BRAND_NAME}",
        "de":    f"{BRAND_NAME}-E-Mail bestätigen",
        "pt-BR": f"Verifique seu e-mail do {BRAND_NAME}",
    },

    # ── Trial lifecycle subjects (Day 0/1/7/14/18/25/30/32/35) ─────────
    "email.trial.day_0.subject": {
        "en-US": f"Your {BRAND_NAME} trial has started",
        "es":    f"Su prueba de {BRAND_NAME} ha comenzado",
        "fr":    f"Votre essai {BRAND_NAME} a commencé",
        "de":    f"Ihre {BRAND_NAME}-Testphase hat begonnen",
        "pt-BR": f"Seu teste do {BRAND_NAME} começou",
    },
    "email.trial.day_1.subject": {
        "en-US": "Set up your first workforce policy",
        "es":    "Configure su primera política laboral",
        "fr":    "Configurez votre première politique RH",
        "de":    "Erste Arbeitsrichtlinie konfigurieren",
        "pt-BR": "Configure sua primeira política de equipe",
    },
    "email.trial.day_7.subject": {
        "en-US": "How's your first week going?",
        "es":    "¿Cómo va su primera semana?",
        "fr":    "Comment se passe votre première semaine ?",
        "de":    "Wie läuft Ihre erste Woche?",
        "pt-BR": "Como está sua primeira semana?",
    },
    "email.trial.day_14.subject": {
        "en-US": "Your trial is halfway through",
        "es":    "Va por la mitad de su prueba",
        "fr":    "Vous êtes à mi-parcours de votre essai",
        "de":    "Halbzeit Ihrer Testphase",
        "pt-BR": "Você está na metade do teste",
    },
    "email.trial.day_18.subject": {
        "en-US": f"Convert your {BRAND_NAME} trial",
        "es":    "Convierta su prueba a un plan de pago",
        "fr":    "Passez à un abonnement payant",
        "de":    "Testphase in ein Abo umwandeln",
        "pt-BR": "Converta seu teste em assinatura",
    },
    "email.trial.day_25.subject": {
        "en-US": f"5 days left in your {BRAND_NAME} trial",
        "es":    f"Quedan 5 días de su prueba {BRAND_NAME}",
        "fr":    f"5 jours restants pour votre essai {BRAND_NAME}",
        "de":    f"Noch 5 Tage in Ihrer {BRAND_NAME}-Testphase",
        "pt-BR": f"Faltam 5 dias no seu teste {BRAND_NAME}",
    },
    "email.trial.day_30.subject": {
        "en-US": f"Your {BRAND_NAME} trial has ended",
        "es":    f"Su prueba de {BRAND_NAME} ha terminado",
        "fr":    f"Votre essai {BRAND_NAME} est terminé",
        "de":    f"Ihre {BRAND_NAME}-Testphase ist beendet",
        "pt-BR": f"Seu teste do {BRAND_NAME} terminou",
    },
    "email.trial.day_32.subject": {
        "en-US": f"Last chance to reactivate {BRAND_NAME}",
        "es":    f"Última oportunidad de reactivar {BRAND_NAME}",
        "fr":    f"Dernière chance pour réactiver {BRAND_NAME}",
        "de":    f"Letzte Chance, {BRAND_NAME} zu reaktivieren",
        "pt-BR": f"Última chance para reativar o {BRAND_NAME}",
    },
    "email.trial.day_35.subject": {
        "en-US": f"{BRAND_NAME} workspace closure notice",
        "es":    f"Aviso de cierre de espacio de trabajo {BRAND_NAME}",
        "fr":    f"Avis de fermeture de l'espace de travail {BRAND_NAME}",
        "de":    f"Mitteilung zur Schließung des {BRAND_NAME}-Arbeitsbereichs",
        "pt-BR": f"Aviso de encerramento do espaço de trabalho {BRAND_NAME}",
    },

    # ── Dunning subjects ────────────────────────────────────────────────
    "email.dunning.day_1.subject": {
        "en-US": f"We couldn't process your {BRAND_NAME} payment",
        "es":    f"No pudimos procesar su pago de {BRAND_NAME}",
        "fr":    f"Nous n'avons pas pu traiter votre paiement {BRAND_NAME}",
        "de":    f"Ihre {BRAND_NAME}-Zahlung konnte nicht verarbeitet werden",
        "pt-BR": f"Não conseguimos processar seu pagamento do {BRAND_NAME}",
    },
    "email.dunning.day_3.subject": {
        "en-US": f"Action needed — {BRAND_NAME} payment still failing",
        "es":    f"Acción necesaria — pago de {BRAND_NAME} aún falla",
        "fr":    f"Action requise — paiement {BRAND_NAME} toujours en échec",
        "de":    f"Aktion erforderlich — {BRAND_NAME}-Zahlung weiterhin fehlerhaft",
        "pt-BR": f"Ação necessária — pagamento do {BRAND_NAME} ainda falhando",
    },
    "email.dunning.day_7.subject": {
        "en-US": f"Final reminder — your {BRAND_NAME} workspace will be restricted",
        "es":    f"Recordatorio final — su {BRAND_NAME} quedará restringido",
        "fr":    f"Dernier rappel — votre espace {BRAND_NAME} sera restreint",
        "de":    f"Letzte Erinnerung — Ihr {BRAND_NAME}-Bereich wird eingeschränkt",
        "pt-BR": f"Lembrete final — seu {BRAND_NAME} será restrito",
    },
    "email.dunning.day_14.subject": {
        "en-US": f"Your {BRAND_NAME} workspace has been restricted",
        "es":    f"Su espacio {BRAND_NAME} ha sido restringido",
        "fr":    f"Votre espace {BRAND_NAME} est restreint",
        "de":    f"Ihr {BRAND_NAME}-Arbeitsbereich ist eingeschränkt",
        "pt-BR": f"Seu espaço {BRAND_NAME} foi restrito",
    },

    # ── Onboarding labels ───────────────────────────────────────────────
    "onboarding.confirm_email":      {"en-US": "Confirm email",          "es": "Confirme su correo",        "fr": "Confirmer l'e-mail",      "de": "E-Mail bestätigen",   "pt-BR": "Confirmar e-mail"},
    "onboarding.first_policy":       {"en-US": "Configure first policy", "es": "Configure su primera política","fr": "Configurer la première politique", "de": "Erste Richtlinie konfigurieren", "pt-BR": "Configure a primeira política"},
    "onboarding.invite_teammate":    {"en-US": "Invite first teammate",  "es": "Invite a un compañero",     "fr": "Invitez votre premier coéquipier", "de": "Erstes Teammitglied einladen",   "pt-BR": "Convide o primeiro colega"},
    "onboarding.review_dashboard":   {"en-US": "Review dashboard",       "es": "Revise el panel",           "fr": "Consulter le tableau de bord",     "de": "Dashboard prüfen",               "pt-BR": "Revisar painel"},
    "onboarding.install_tools":      {"en-US": "Install required tools", "es": "Instale las herramientas",  "fr": "Installer les outils requis",      "de": "Erforderliche Tools installieren", "pt-BR": "Instalar ferramentas"},
    "onboarding.review_billing":     {"en-US": "Review billing / trial", "es": "Revise facturación / prueba","fr": "Vérifier facturation / essai",     "de": "Abrechnung / Testphase prüfen",  "pt-BR": "Revisar cobrança / teste"},

    # ── Marketing consent (GDPR / UK GDPR opt-in copy) ──────────────────
    "consent.marketing.label": {
        "en-US": "Send me product updates and tips. I can unsubscribe at any time.",
        "en-GB": "Send me product updates and tips. I can unsubscribe at any time.",
        "es":    "Envíenme actualizaciones de producto y consejos. Puedo darme de baja en cualquier momento.",
        "fr":    "Envoyez-moi des nouveautés produit et des conseils. Je peux me désabonner à tout moment.",
        "de":    "Senden Sie mir Produktneuigkeiten und Tipps. Ich kann mich jederzeit abmelden.",
        "pt-BR": "Envie-me novidades e dicas. Posso cancelar a inscrição a qualquer momento.",
    },
}


def t(key: str, locale: Optional[str] = None, **kwargs) -> str:
    """Look up `key` in the active locale with fallback chain
    locale → base-language → en-US. Supports {placeholder} formatting
    via kwargs.

    Unknown keys are returned verbatim (returned to caller as-is) so
    missing translations show up obviously in QA without crashing
    production.
    """
    loc = _normalize(locale)
    row = STRINGS.get(key)
    if row is None:
        return key  # surface the missing key — easier to spot in QA than silent fallback

    if loc in row:
        return row[loc].format(**kwargs) if kwargs else row[loc]

    # Base-language fallback (e.g. en-GB → en-US, pt-BR → pt → en-US).
    base = loc.split("-")[0]
    for cand_loc, val in row.items():
        if cand_loc.startswith(base + "-") or cand_loc == base:
            return val.format(**kwargs) if kwargs else val

    # Final fallback: en-US.
    val = row.get(DEFAULT_LOCALE, key)
    return val.format(**kwargs) if kwargs else val


def supported_locales() -> tuple:
    return LOCALES
