#!/usr/bin/env python3
"""Generate the English, French and Arabic versions of the LeanTrace site.

The generator keeps the English pages as the source of truth. It adds the shared
language switcher to every English page, creates complete static pages under
fr/ and ar/, translates visible HTML text, translated attributes and JSON-LD,
and writes localized FAQ indexes.

Translations are cached in scripts/translations-fr.json and
scripts/translations-ar.json. Missing strings are fetched in batches from the
public Google translate endpoint; regeneration after an unrelated source change
therefore reuses the existing cache and only translates new text.
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import time
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FR_DIR = ROOT / "fr"
AR_DIR = ROOT / "ar"
SCRIPT_DIR = ROOT / "scripts"

PAGES = [
    ("index.html", "index"),
    ("solution.html", "solution"),
    ("pricing.html", "pricing"),
    ("about.html", "about"),
    ("contact.html", "contact"),
    ("partners.html", "partners"),
    ("faq.html", "faq"),
    ("engineering.html", "engineering"),
    ("getting-started.html", "getting-started"),
    ("build-or-buy.html", "build-or-buy"),
    ("sandbox.html", "sandbox"),
    ("demo.html", "demo"),
    ("verified-behavior.html", "verified-behavior"),
    ("user-guide.html", "user-guide"),
    ("policies.html", "policies"),
]

EXCLUDED_TEXT_TAGS = {"script", "style", "code", "pre", "kbd", "samp", "textarea"}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
TRANSLATABLE_ATTRS = {"alt", "aria-label", "placeholder", "title", "data-label"}
ASSET_EXTENSIONS = {
    ".css", ".js", ".mjs", ".cjs", ".png", ".jpg", ".jpeg", ".webp", ".gif",
    ".svg", ".mp4", ".vtt", ".csv", ".json", ".md", ".ico", ".woff", ".woff2",
}
EXTERNAL_PREFIXES = ("http://", "https://", "mailto:", "tel:", "data:", "//")

SWITCHER_MARKUP = """<div class="lang-switcher" data-page="{page}">
  <button class="lang-trigger" type="button" aria-haspopup="listbox" aria-expanded="false">
    <span class="globe" aria-hidden="true">🌐</span>
    <span>{label}</span>
  </button>
  <div class="lang-dropdown" role="listbox"></div>
</div>"""


ARABIC_FONT_HEAD = """  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Arabic:wght@400;600;700&display=swap" rel="stylesheet">
  <style>html[dir="rtl"] body { font-family: "Noto Sans Arabic", system-ui, sans-serif; }</style>"""


def language_label(lang: str) -> str:
    return {"en": "English", "fr": "Français", "ar": "العربية"}.get(lang, "English")


def canonical_url(lang: str, page_file: str) -> str:
    if lang == "en":
        return "https://leantrace.org/" if page_file == "index.html" else f"https://leantrace.org/{page_file}"
    suffix = "" if page_file == "index.html" else page_file
    return f"https://leantrace.org/{lang}/{suffix}"


PRESERVED_EXACT_STRINGS = {
    # Brand and product names — never translated
    "LeanTrace", "LEANTRACE",
    # Data layer names — always kept in English (product terminology)
    "Raw", "Silver", "Gold", "RAW", "SILVER", "GOLD",
    # Plan names — always kept in English
    "Starter", "Team", "Growth", "Enterprise",
    "STARTER", "TEAM", "GROWTH", "ENTERPRISE",
    # Technical acronyms — kept in English
    "SQL", "BI", "CRM", "API", "TOTP", "IP", "FAQ", "SHA-256",
    # Third-party brands — kept in English
    "Tableau", "GitHub", "Formspree", "YouTube", "LinkedIn",
    "TABLEAU", "GITHUB", "FORMSPREE", "YOUTUBE", "LINKEDIN",
    # Switcher UI labels
    "English", "Français", "العربية",
    "Noto Sans Arabic",
}

JSON_TECHNICAL_KEYS = {"@type", "applicationCategory", "operatingSystem", "priceCurrency"}

# Human-reviewed page text, keyed by the English source string. It wins over
# every other source and skips the machine-translation cleanups.
REVIEWED_TRANSLATIONS = {
    lang: json.loads(path.read_text(encoding="utf-8"))
    for lang in ("fr", "ar")
    if (path := SCRIPT_DIR / f"reviewed-{lang}.json").exists()
}

# Hand-checked labels keep navigation, page titles and product layer names exact.
# All other strings use the cached translation plus the glossary normalization below.
MANUAL_TRANSLATIONS = {
    "Menu": {"fr": "Menu", "ar": "القائمة"},
    "Main navigation": {"fr": "Navigation principale", "ar": "التنقل الرئيسي"},
    "Open:": {"fr": "Ouvrez :", "ar": "افتح :"},
    "Outcome:": {"fr": "Résultat :", "ar": "النتيجة :"},
    "Close menu": {"fr": "Fermer le menu", "ar": "إغلاق القائمة"},
    "Home": {"fr": "Accueil", "ar": "الرئيسية"},
    "Solution": {"fr": "Solution", "ar": "الحل"},
    "Evidence": {"fr": "Preuves", "ar": "الأدلة"},
    "Engineering paper": {"fr": "Dossier technique", "ar": "المذكرة التقنية"},
    "Demo": {"fr": "Démo", "ar": "عرض توضيحي"},
    "Getting started": {"fr": "Démarrer", "ar": "البدء"},
    "User guide": {"fr": "Guide utilisateur", "ar": "دليل المستخدم"},
    "Pricing": {"fr": "Tarifs", "ar": "الأسعار"},
    "Build or buy": {"fr": "Faire ou acheter", "ar": "بناء أم شراء"},
    "Partners": {"fr": "Partenaires", "ar": "الشركاء"},
    "About": {"fr": "À propos", "ar": "عن LeanTrace"},
    "Contact": {"fr": "Contact", "ar": "اتصل بنا"},
    "Data handling": {"fr": "Traitement des données", "ar": "معالجة البيانات"},
    "Website privacy": {"fr": "Confidentialité", "ar": "الخصوصية"},
    "About LeanTrace": {"fr": "À propos de LeanTrace", "ar": "عن LeanTrace"},
    "Contact LeanTrace": {"fr": "Contacter LeanTrace", "ar": "اتصل بـ LeanTrace"},
    "Contact LeanTrace.": {"fr": "Contacter LeanTrace.", "ar": "اتصل بـ LeanTrace."},
    "About — LeanTrace": {"fr": "À propos — LeanTrace", "ar": "عن LeanTrace"},
    "Contact — LeanTrace": {"fr": "Contact — LeanTrace", "ar": "اتصل بنا — LeanTrace"},
    "Pricing — LeanTrace": {"fr": "Tarifs — LeanTrace", "ar": "الأسعار — LeanTrace"},
    "Product demo — LeanTrace": {"fr": "Démo produit — LeanTrace", "ar": "عرض المنتج — LeanTrace"},
    "Public sandbox — LeanTrace": {"fr": "Bac à sable public — LeanTrace", "ar": "البيئة التجريبية العامة — LeanTrace"},
    "Solution — LeanTrace": {"fr": "Solution — LeanTrace", "ar": "الحل — LeanTrace"},
    "User guide — LeanTrace": {"fr": "Guide utilisateur — LeanTrace", "ar": "دليل المستخدم — LeanTrace"},
    "Verified behavior — LeanTrace": {"fr": "Comportement vérifié — LeanTrace", "ar": "السلوك الموثّق — LeanTrace"},
    "Engineering paper: ingestion and resource management — LeanTrace": {
        "fr": "Dossier technique : ingestion et gestion des ressources — LeanTrace",
        "ar": "المذكرة التقنية: الاستيعاب وإدارة الموارد — LeanTrace",
    },
    "Gold data and Silver provenance": {"fr": "Données Gold et provenance Silver", "ar": "بيانات Gold وأصل Silver"},
    "Publish Gold": {"fr": "Publier Gold", "ar": "انشر Gold"},
    "Refresh Gold": {"fr": "Actualiser Gold", "ar": "حدّث Gold"},
    "Current Gold pointers": {"fr": "Pointeurs Gold actuels", "ar": "مؤشرات Gold الحالية"},
    "Gold output": {"fr": "Sortie Gold", "ar": "مخرجات Gold"},
    "Gold tables to synchronize": {"fr": "Tables Gold à synchroniser", "ar": "جداول Gold المطلوب مزامنتها"},
    "Synchronize verified Gold to a database": {"fr": "Synchroniser Gold vérifié vers une base de données", "ar": "زامِن Gold المتحقق منه إلى قاعدة بيانات"},
    "Access Raw and Silver": {"fr": "Accéder à Raw et Silver", "ar": "الوصول إلى Raw وSilver"},
    "Can consumers access Raw and Silver?": {"fr": "Les consommateurs peuvent-ils accéder à Raw et Silver ?", "ar": "هل يمكن للمستهلكين الوصول إلى Raw وSilver؟"},
    "01 — RAW": {"fr": "01 — RAW", "ar": "01 — RAW"},
    "02 — SILVER": {"fr": "02 — SILVER", "ar": "02 — SILVER"},
    "03 — GOLD": {"fr": "03 — GOLD", "ar": "03 — GOLD"},
    "Ready for": {"fr": "Prêtes pour les", "ar": "جاهزة لاتخاذ"},
    "decisions.": {"fr": "décisions.", "ar": "القرارات."},
    "Your data.": {"fr": "Vos données.", "ar": "بياناتك."},
    "15 configured public sources; 22 published Gold tables; Raw → Silver → Gold → Destination": {
        "fr": "15 sources publiques configurées ; 22 tables Gold publiées ; Raw → Silver → Gold → Destination",
        "ar": "15 مصدرًا عامًا مُهيَّأً؛ 22 جدول Gold منشورًا؛ Raw → Silver → Gold → الوجهة",
    },
    'Open': {"fr": 'Ouvrez', "ar": 'افتح'},
    'Preserve. Validate. Publish.': {"fr": 'Préservez. Validez. Publiez.', "ar": 'احفظ. تحقق. انشر.'},
    'Publish with purpose.': {"fr": 'Publiez avec un objectif.', "ar": 'انشر بهدف واضح.'},
    'Your business.': {"fr": 'Votre activité.', "ar": 'عملك.'},
    '02 / YOUR BUSINESS SCHEMA': {"fr": '02 / VOTRE SCHÉMA MÉTIER', "ar": '02 / مخطط أعمالك'},
    '01 / THE WORKFLOW': {"fr": '01 / LE FLUX DE TRAVAIL', "ar": '01 / سير العمل'},
    'Let’s talk →': {"fr": 'Parlons-en →', "ar": 'لنتحدث →'},
    'Let’s talk about your data.': {"fr": 'Parlons de vos données.', "ar": 'لنتحدث عن بياناتك.'},
    'Let’s put your': {"fr": 'Mettons vos', "ar": 'لنضع'},
    'data in motion.': {"fr": 'données en mouvement.', "ar": 'بياناتك في الحركة.'},
    'Connect your sources. Apply your rules. Publish results with a clear origin. LeanTrace keeps the original, applies your rules, and publishes what you can inspect — with digital fingerprints from received files to published datasets.': {"fr": "Connectez vos sources. Appliquez vos règles. Publiez des résultats avec une origine claire. LeanTrace conserve l'original, applique vos règles et publie ce que vous pouvez inspecter — avec des empreintes numériques depuis les fichiers reçus jusqu'aux ensembles de données publiés.", "ar": 'اربط مصادرك. طبّق قواعدك. انشر النتائج بأصل واضح. يحتفظ LeanTrace بالنسخة الأصلية، ويطبّق قواعدك، وينشر ما يمكنك فحصه — مع بصمات رقمية من الملفات المستلمة إلى مجموعات البيانات المنشورة.'},
    'LeanTrace hosted plans from $2,000 per month, billed annually in one payment, excluding taxes. Traceable data workflows, quality checks, Gold publication and platform operation in one subscription.': {"fr": 'Forfaits hébergés LeanTrace à partir de 2 000 $ par mois, facturés annuellement en un seul paiement, hors taxes. Flux de travail de données traçables, contrôles de qualité, publication Gold et fonctionnement de la plateforme dans un seul abonnement.', "ar": 'تبدأ خطط LeanTrace المستضافة من 2,000 دولار شهريًا، وتُفوتر سنويًا في دفعة واحدة، باستثناء الضرائب. سير عمل بيانات قابل للتتبع وفحوصات جودة ونشر Gold وتشغيل المنصة في اشتراك واحد.'},
    'Prices in USD, excluding taxes. Subscriptions are billed annually in one payment.': {"fr": 'Tarifs en USD, hors taxes. Les abonnements sont facturés annuellement en un seul versement.', "ar": 'الأسعار بالدولار الأمريكي، باستثناء الضرائب. تُفوتر الاشتراكات سنويًا في دفعة واحدة.'},
    'Predictable pricing.': {"fr": 'Une tarification prévisible.', "ar": 'تسعير يمكن التنبؤ به.'},
    'Scope your deployment ↗': {"fr": 'Définissez le périmètre de votre déploiement ↗', "ar": 'حدّد نطاق نشرك ↗'},
    'Capacity and service commitments agreed for your deployment.': {"fr": 'Engagements de capacité et de service convenus pour votre déploiement.', "ar": 'التزامات السعة والخدمة المتفق عليها لنشرك.'},
    'Annual subscription, accounts and technical allowances': {"fr": 'Abonnement annuel, comptes et limites techniques', "ar": 'الاشتراك السنوي والحسابات والحدود الفنية'},
    'IP allowlist': {"fr": "Liste d'adresses IP autorisées", "ar": 'قائمة عناوين IP المسموح بها'},
    'Check the enabled Gold schedule and its execution status, then Refresh Gold': {"fr": "Vérifiez la planification Gold activée et son statut d'exécution, puis actualisez Gold.", "ar": 'تحقق من جدولة Gold المفعّلة وحالة تنفيذها، ثم حدّث Gold.'},
    'Gold schedule checks already current': {"fr": 'Contrôles de planification Gold déjà à jour', "ar": 'فحوصات جدولة Gold محدّثة بالفعل'},
    'Actual CRM extraction and Silver schedule events reporting success.': {"fr": "Événements réels d'extraction CRM et de planification Silver signalant un succès.", "ar": 'أحداث استخراج CRM وجدولة Silver الفعلية التي أبلغت عن النجاح.'},
    'Scheduled runs': {"fr": 'Exécutions planifiées', "ar": 'عمليات تشغيل مجدولة'},
    '3. Receive Raw and produce an initial Silver run': {"fr": '3. Recevez les données Raw et produisez une première exécution Silver', "ar": '3. استقبل بيانات Raw وأنتج تشغيل Silver أوليًا'},
    '5. Review the next scheduled Silver run': {"fr": '5. Consultez la prochaine exécution Silver planifiée', "ar": '5. راجع تشغيل Silver المجدول التالي'},
    'Confirm the displayed active contract before the next scheduled Silver run.': {"fr": 'Confirmez le contrat actif affiché avant la prochaine exécution Silver planifiée.', "ar": 'أكّد العقد النشط المعروض قبل تشغيل Silver المجدول التالي.'},
    'Detailed NYC Taxi Gold publication completed from the Silver run finished before the stop.': {"fr": "Publication Gold détaillée NYC Taxi terminée à partir de l'exécution Silver achevée avant l'arrêt.", "ar": 'اكتمل نشر Gold التفصيلي لـ NYC Taxi من تشغيل Silver الذي انتهى قبل الإيقاف.'},
    'NYC Taxi rows quarantined per Silver run': {"fr": 'Lignes NYC Taxi mises en quarantaine par exécution Silver', "ar": 'صفوف NYC Taxi المعزولة لكل تشغيل Silver'},
    'Collection and Silver have separate schedules. Schedule the stages according to when fresh source data becomes available and when consumers need a publication. A late scheduled step runs once; missed turns are not replayed as a backlog. Scheduling depends on the hosted application being operational.': {"fr": "L'ingestion et Silver ont des planifications distinctes. Planifiez les étapes selon le moment où de nouvelles données sources deviennent disponibles et celui où les consommateurs ont besoin d'une publication. Une étape planifiée en retard s'exécute une fois ; les passages manqués ne sont pas rejoués en rattrapage. La planification dépend du fonctionnement de l'application hébergée.", "ar": 'للاستقبال وSilver جدولان زمنيان منفصلان. حدّد مواعيد المراحل وفقًا لوقت توفر بيانات المصدر الجديدة ووقت حاجة المستهلكين إلى النشر. تُنفّذ الخطوة المجدولة المتأخرة مرة واحدة، ولا تُعاد الدورات الفائتة كمتأخرات. تعتمد الجدولة على تشغيل التطبيق المستضاف.'},
    '. For an individual SQL transformation, use the following table schedule.': {"fr": '. Pour une transformation SQL individuelle, utilisez la planification de table suivante.', "ar": '. لتحويل SQL فردي، استخدم جدولة الجدول التالي.'},
    'Open the sandbox repository': {"fr": 'Ouvrir le dépôt du bac à sable', "ar": 'افتح مستودع البيئة التجريبية'},
    'Try the GitHub sandbox ↗': {"fr": 'Essayez le bac à sable GitHub ↗', "ar": 'جرّب البيئة التجريبية على GitHub ↗'},
    'What the public LeanTrace sandbox reproduces, and what it does not.': {"fr": "Ce que le bac à sable public LeanTrace reproduit, et ce qu'il ne reproduit pas.", "ar": 'ما تعيد البيئة التجريبية العامة في LeanTrace إنتاجه وما لا تعيده.'},
    'Create source definitions and schedule collection': {"fr": 'Créer des définitions de source et planifier la collecte', "ar": 'إنشاء تعريفات المصادر وجدولة الاستقبال'},
    'Read the CRM qualification summary →': {"fr": 'Lire le résumé de validation CRM →', "ar": 'اقرأ ملخص اختبار تحقق CRM →'},
    'Review the qualification report': {"fr": 'Consulter le rapport de validation', "ar": 'راجع تقرير التحقق'},
    'See the full qualification report →': {"fr": 'Voir le rapport de validation complet →', "ar": 'اطّلع على تقرير التحقق الكامل →'},
    'live CRM qualification': {"fr": 'validation CRM en direct', "ar": 'اختبار تحقق CRM المباشر'},
    'verified qualification': {"fr": 'validation vérifiée', "ar": 'اختبار تحقق موثّق'},
    'qualification scope and results': {"fr": 'périmètre et résultats de la validation', "ar": 'نطاق التحقق ونتائجه'},
    'Approximately 36-hour end-to-end qualification': {"fr": "Validation complète d'environ 36 heures", "ar": 'تحقق شامل من طرف إلى طرف لمدة 36 ساعة تقريبًا'},
    'approximately 36-hour end-to-end qualification': {"fr": "validation complète d'environ 36 heures", "ar": 'تحقق شامل من طرف إلى طرف لمدة 36 ساعة تقريبًا'},
    'Approximately 36-hour complete workflow': {"fr": "Flux de travail complet d'environ 36 heures", "ar": 'سير عمل كامل لمدة 36 ساعة تقريبًا'},
    'BUSINESS MODEL / FUNCTIONAL QUALIFICATION': {"fr": 'MODÈLE MÉTIER / VALIDATION FONCTIONNELLE', "ar": 'نموذج العمل / التحقق الوظيفي'},
    'Your data. Working for you.': {"fr": 'Vos données. Elles travaillent pour vous.', "ar": 'بياناتك. تعمل من أجلك.'},
    'Make quality explicit.': {"fr": 'Rendez la qualité explicite.', "ar": 'اجعل الجودة واضحة.'},
    'Prepare complete files before publication.': {"fr": 'Préparez des fichiers complets avant publication.', "ar": 'قم بإعداد الملفات كاملة قبل النشر.'},
    'Each business need has its data.': {"fr": 'Chaque besoin métier a ses données.', "ar": 'كل احتياج عمل له بياناته.'},
    'Something goes wrong.': {"fr": 'Quelque chose se passe mal.', "ar": 'حدث خطأ ما.'},
    'You hear about it first.': {"fr": 'Vous êtes prévenu en premier.', "ar": 'ستكون أول من يعلم.'},
    '15 sources.': {"fr": '15 sources.', "ar": '15 مصدرًا.'},
    'Connected.': {"fr": 'Connectée.', "ar": 'متصل.'},
    'Watch it in action →': {"fr": 'Voyez-le en action →', "ar": 'شاهده أثناء العمل →'},
    'Published commission.': {"fr": 'Commission publiée.', "ar": 'العمولة المنشورة.'},
    'Raw · Preserve': {"fr": 'Raw · Préserver', "ar": 'Raw · الحفظ'},
    'BUSINESS WORKFLOW / MODEL TO BI': {"fr": 'FLUX DE TRAVAIL MÉTIER / MODÈLE VERS BI', "ar": 'سير عمل الأعمال / من النموذج إلى BI'},
    'Order 1, North, 12.50': {"fr": 'Order 1, North, 12.50', "ar": 'Order 1, North, 12.50'},
    'Order 1, North, 99.00': {"fr": 'Order 1, North, 99.00', "ar": 'Order 1, North, 99.00'},
    'Order 2, South, 21.00': {"fr": 'Order 2, South, 21.00', "ar": 'Order 2, South, 21.00'},
    'Order 3, South, −4.00': {"fr": 'Order 3, South, −4.00', "ar": 'Order 3, South, −4.00'},
    'Confirm that North is 12.50 and South is 21.00. Choose the refresh or live-connection settings supported by your connector.': {"fr": "Confirmez que North vaut 12.50 et South vaut 21.00. Choisissez les paramètres d'actualisation ou de connexion en direct pris en charge par votre connecteur.", "ar": 'تأكد من أن North تساوي 12.50 وSouth تساوي 21.00. اختر إعدادات التحديث أو الاتصال المباشر التي يدعمها الموصل.'},
    'Current Gold result for the four-record exercise: North totals 12.50 and South totals 21.00, with one accepted order per region.': {"fr": "Résultat Gold actuel pour l'exercice à quatre enregistrements : North totalise 12.50 et South totalise 21.00, avec une commande acceptée par région.", "ar": 'نتيجة Gold الحالية للتمرين المكون من أربعة سجلات: إجمالي North هو 12.50 وإجمالي South هو 21.00، مع طلب واحد مقبول لكل منطقة.'},
    'Expected result: North totals 12.50 and South totals 21.00.': {"fr": 'Résultat attendu : North totalise 12.50 et South totalise 21.00.', "ar": 'النتيجة المتوقعة: إجمالي North هو 12.50 وإجمالي South هو 21.00.'},
}


def needs_translation(value: str) -> bool:
    if not value:
        return False
    if any(value in reviewed for reviewed in REVIEWED_TRANSLATIONS.values()):
        # Reviewed text, including French number formats such as "2 000 $".
        return True
    if not re.search(r"[A-Za-z]", value):
        return False
    if value in MANUAL_TRANSLATIONS:
        # Hand-checked labels such as "Open:" must reach the translation path
        # even though the anti-code filter below would skip them.
        return True
    if value in PRESERVED_EXACT_STRINGS:
        return False
    if re.fullmatch(r"https?://\S+|mailto:\S+|tel:\S+|data:\S+", value):
        return False
    # Paths, code identifiers and command fragments are not natural language.
    if " " not in value and re.search(r"[_/:?=&+~#%]|\d", value):
        return False
    return True


def _replace_plan_forms(result: str, english: str, forms: list[tuple[str, str]]) -> str:
    """Replace Arabic plan-name variants, keeping attached prefixes readable."""
    for variant, replacement in forms:
        result = result.replace(variant, replacement)
    return result


def polish_translation(source: str, translation: str, lang: str) -> str:
    """Keep product names, data layers and plans stable in every language.

    Terms like Raw, Silver, Gold, Starter, Team, Growth, Enterprise, BI, CRM,
    API, Tableau, YouTube and GitHub stay in English. Source-guided cleanups
    fix recurring mistranslations without touching unrelated sentences.
    """
    reviewed = REVIEWED_TRANSLATIONS.get(lang, {}).get(source)
    if reviewed:
        # Human-reviewed text is final: the glossary fixes below are for
        # machine output only and would damage correct French.
        return reviewed
    manual = MANUAL_TRANSLATIONS.get(source)
    if manual and lang in manual:
        return manual[lang]
    result = translation.replace("\u200b", "").replace("\u200c", "").replace("\u200d", "")
    if lang == "fr":
        # Brand
        result = result.replace("Leantrace", "LeanTrace").replace("LEANTrace", "LEANTRACE")
        # Data layer names — replace any translated variant back to English
        result = re.sub(r"\bBrut(?:es?)?\b", "Raw", result, flags=re.IGNORECASE)
        result = re.sub(r"\bArgent\b", "Silver", result, flags=re.IGNORECASE)
        result = re.sub(r"\bl['’]argent\b", "Silver", result)
        result = re.sub(r"\bd['’]argent\b", "de Silver", result)
        result = re.sub(r"\bl['’]or\b", "Gold", result)
        result = re.sub(r"\bd['’]or\b", "de Gold", result)
        result = re.sub(r"\bde l['’]or\b", "de Gold", result)
        result = re.sub(r"\bOr\b", "Gold", result)
        result = re.sub(r"\bTableaux d['’]or\b", "Tables Gold", result)
        result = re.sub(r"\btableaux d['’]or\b", "tables Gold", result)
        result = re.sub(r"\bTableau d['’]or\b", "Table Gold", result)
        result = re.sub(r"\btableau d['’]or\b", "table Gold", result)
        result = re.sub(r"\bTables? d['’](Silver|Gold|Raw)\b", lambda m: ("Tables " if m.group(0).startswith("T") else "tables ") + m.group(1), result)
        result = re.sub(r"\bd['’](Silver|Gold|Raw)\b", r"de \1", result)
        result = re.sub(r"\b([Tt]ables?) de (Gold|Silver|Raw)\b", r"\1 \2", result)
        result = re.sub(r"\b[Tt]ables Gold publiés\b", "Tables Gold publiées", result)
        result = re.sub(r"\btables Gold publiés\b", "tables Gold publiées", result)
        # Accidentally translated identifiers and glued words
        for wrong, right in (
            ("commandes_par_région", "orders_by_region"),
            ("montant_commandes", "orders_amount"),
            ("commandes_json", "orders_json"),
            ("commandes_api", "orders_api"),
            ("commandes_demo", "orders_demo"),
            ("tableorders_", "table orders_"),
            ("tablecommandes_", "table orders_"),
        ):
            result = result.replace(wrong, right)
        result = re.sub(r"\btable(?=(?:orders_|commandes_)[A-Za-z0-9_]+)", "table ", result)
        # Table is feminine in French and "métier" as an adjective is invariable
        result = re.sub(r"\bce table\b", "cette table", result)
        result = re.sub(r"\bun table\b", "une table", result)
        result = re.sub(r"\ble table\b", "la table", result)
        result = re.sub(r"\bdu table\b", "de la table", result)
        result = re.sub(r"\bau table\b", "à la table", result)
        result = result.replace("tables métiers", "tables métier").replace("Tables métiers", "Tables métier")
        result = result.replace("tableaux métiers", "tables métier").replace("tableaux métier", "tables métier")
        # Plan names — keep English; fix common mis-translations
        result = re.sub(r"\bd[ée]marreur\b", "Starter", result, flags=re.IGNORECASE)
        if re.search(r"\bTeam\b", source):
            result = result.replace("L'équipe", "Team").replace("l'équipe", "Team")
            result = result.replace("L’équipe", "Team").replace("l’équipe", "Team")
            result = re.sub(r"\b[ÉE]quipe\b", "Team", result)
        if re.search(r"\bGrowth\b", source):
            result = result.replace("Croissance", "Growth").replace("croissance", "Growth")
            result = result.replace("la Growth", "Growth").replace("La Growth", "Growth")
        if re.search(r"\bEnterprise\b", source):
            result = result.replace("L'entreprise", "Enterprise").replace("l'entreprise", "Enterprise")
            result = result.replace("L’entreprise", "Enterprise").replace("l’entreprise", "Enterprise")
            result = result.replace("captures d'écran d'entreprise", "captures d'écran Enterprise")
            result = result.replace("captures d'écran d’entreprise", "captures d’écran Enterprise")
            result = result.replace("captures d'écran d'Enterprise", "captures d'écran Enterprise")
            result = result.replace("captures d'écran d’Enterprise", "captures d’écran Enterprise")
            result = result.replace("commission entreprise", "commission Enterprise")
            result = result.replace("aux Entreprises", "à Enterprise").replace("aux entreprises", "à Enterprise")
            result = result.replace("Explorer Entreprise", "Explorez Enterprise").replace("Explorer Enterprise", "Explorez Enterprise")
            result = re.sub(r"\bEntreprise\b", "Enterprise", result)
            result = result.replace("de Enterprise", "d'Enterprise")
            result = result.replace("que Enterprise", "qu'Enterprise")
        # Technical terms
        result = re.sub(r"\bintelligence d[' ’]affaires\b", "BI", result, flags=re.IGNORECASE)
        result = re.sub(r"\bgestion de la relation client\b", "CRM", result, flags=re.IGNORECASE)
        result = re.sub(r"\binterface de programmation\b", "API", result, flags=re.IGNORECASE)
        # Third-party brands
        result = re.sub(r"\bYoutube\b", "YouTube", result)
        result = re.sub(r"\bGithub\b", "GitHub", result)
        # Recurring mistranslations, guided by the English source word.
        if re.search(r"\bruns?\b", source, re.IGNORECASE):
            result = result.replace("de la course", "de l'exécution")
            result = result.replace("De la course", "De l'exécution")
            result = re.sub(r"\bCourses\b", "Exécutions", result)
            result = re.sub(r"\bcourses\b", "exécutions", result)
            result = re.sub(r"\bCourse\b", "Exécution", result)
            result = re.sub(r"\bcourse\b", "exécution", result)
            result = result.replace("la exécution", "l'exécution").replace("La exécution", "L'exécution")
        if re.search(r"\b(?:files?|folders?|records?)\b", source, re.IGNORECASE):
            has_files = re.search(r"\bfiles?\b", source, re.IGNORECASE) is not None
            has_records = re.search(r"\brecords?\b", source, re.IGNORECASE) is not None
            has_folders = re.search(r"\bfolders?\b", source, re.IGNORECASE) is not None
            if has_files and not has_records and not has_folders:
                result = re.sub(
                    r"\b[Dd]ossiers?\b",
                    lambda m: ("Fichier" if m.group(0).lower() == "dossier" else "Fichiers") if m.group(0)[0].isupper()
                    else ("fichier" if m.group(0).lower() == "dossier" else "fichiers"),
                    result,
                )
            elif has_records and not has_files and not has_folders:
                result = re.sub(
                    r"\b[Dd]ossiers?\b",
                    lambda m: ("Enregistrement" if m.group(0).lower() == "dossier" else "Enregistrements") if m.group(0)[0].isupper()
                    else ("enregistrement" if m.group(0).lower() == "dossier" else "enregistrements"),
                    result,
                )
            if has_records:
                result = result.replace("Dossiers rejetés", "Enregistrements rejetés").replace("dossiers rejetés", "enregistrements rejetés")
                result = result.replace("fichiers acceptés", "enregistrements acceptés").replace("fichiers rejetés", "enregistrements rejetés")
                if has_files:
                    result = result.replace("dossiers vérifiés", "fichiers vérifiés").replace("Dossiers vérifiés", "Fichiers vérifiés")
                    result = result.replace("dossiers acceptés", "enregistrements acceptés").replace("Dossiers acceptés", "Enregistrements acceptés")
                if not re.search(r"\bdocuments?\b", source, re.IGNORECASE):
                    result = result.replace("des documents publiés", "des enregistrements publiés").replace("documents publiés", "enregistrements publiés")
                result = result.replace("quatre records", "quatre enregistrements")
        result = result.replace("du fichiers commercial pertinent", "de l'enregistrement métier pertinent")
        result = result.replace("du fichier commercial pertinent", "de l'enregistrement métier pertinent")
        result = result.replace("du dossier commercial pertinent", "de l'enregistrement métier pertinent")
        result = result.replace("dossier commercial pertinent", "enregistrement métier pertinent")
        result = result.replace("au fichiers commercial", "à l'enregistrement métier").replace("au fichier commercial", "à l'enregistrement métier")
        if re.search(r"\btables?\b", source, re.IGNORECASE):
            result = re.sub(r"\bTableaux\b", "Tables", result)
            result = re.sub(r"\btableaux\b", "tables", result)
            if not re.search(r"\bTableau\b", source):
                result = re.sub(r"\bTableau\b(?! de bord)", "Table", result)
                result = re.sub(r"\btableau\b(?! de bord)", "table", result)
        if re.search(r"\bschedul", source, re.IGNORECASE) and re.search(r"\b(?:business hours|hours)\b", source, re.IGNORECASE) is None:
            result = result.replace("horaires", "planifications").replace("horaire", "planification")
            result = result.replace("Horaires", "Planifications").replace("Horaire", "Planification")
        if re.search(r"\bschedul", source, re.IGNORECASE) and re.search(r"\bcalendar\b", source, re.IGNORECASE) is None:
            result = result.replace("calendriers", "planifications").replace("Calendriers", "Planifications")
            for wrong, right in (
                ("Le calendrier", "La planification"), ("le calendrier", "la planification"),
                ("Un calendrier", "Une planification"), ("un calendrier", "une planification"),
                ("Ce calendrier", "Cette planification"), ("ce calendrier", "cette planification"),
                ("Du calendrier", "De la planification"), ("du calendrier", "de la planification"),
                ("Au calendrier", "À la planification"), ("au calendrier", "à la planification"),
                ("Calendrier", "Planification"), ("calendrier", "planification"),
            ):
                result = result.replace(wrong, right)
        if re.search(r"\bschedul", source, re.IGNORECASE):
            for wrong, right in (
                ("Le calendrier Gold", "La planification Gold"),
                ("le calendrier Gold", "la planification Gold"),
                ("calendrier Gold", "planification Gold"),
                ("Le calendrier enregistré", "La planification enregistrée"),
                ("le calendrier enregistré", "la planification enregistrée"),
                ("calendrier enregistré", "planification enregistrée"),
                ("au calendrier", "à la planification"), ("du calendrier", "de la planification"),
                ("Le programme Gold", "La planification Gold"), ("le programme Gold", "la planification Gold"),
                ("programme Gold", "planification Gold"),
                ("plannings sources", "planifications des sources"),
                ("plannings d'extraction", "planifications d'extraction"),
                ("plannings", "planifications"), ("planning", "planification"),
                ("programmation automatique", "planification automatique"),
                ("traitement programmé", "traitement planifié"),
                ("extraction programmée", "extraction planifiée"),
                ("publication programmée", "publication planifiée"),
                ("programmez", "planifiez"), ("Programmez", "Planifiez"),
            ):
                result = result.replace(wrong, right)
            for wrong, right in (
                ("programmées", "planifiées"), ("programmée", "planifiée"),
                ("programmés", "planifiés"), ("programmé", "planifié"),
                ("programmation", "planification"),
            ):
                result = result.replace(wrong, right).replace(wrong.capitalize(), right.capitalize())
            result = result.replace("La planification Gold publiait", "La planification Gold a publié")
            result = result.replace("planification Gold publiait", "planification Gold a publié")
        if re.search(r"\b(?:zero|no)\b", source, re.IGNORECASE):
            result = result.replace("avec aucune", "sans aucune").replace("avec aucun", "sans aucun")
        if re.search(r"\bschedul", source, re.IGNORECASE) and re.search(r"\bchecks?\b", source, re.IGNORECASE):
            result = result.replace("Chèques", "Contrôles").replace("chèques", "contrôles")
        if re.search(r"\bchecks?\b|\bchecking\b", source, re.IGNORECASE):
            result = result.replace("Chèques", "Contrôles").replace("chèques", "contrôles")
            result = result.replace("Chèque", "Contrôle").replace("chèque", "contrôle")
        if re.search(r"\bgrants?\b", source, re.IGNORECASE):
            result = result.replace("subventions", "autorisations").replace("Subventions", "Autorisations")
            result = result.replace("subvention", "autorisation").replace("Subvention", "Autorisation")
        if re.search(r"\benterprise\b", source, re.IGNORECASE) and re.search(r"\bmodels?\b", source, re.IGNORECASE):
            result = result.replace("modèle d'entreprise", "modèle métier").replace("Modèle d'entreprise", "Modèle métier")
            result = result.replace("modèle d’entreprise", "modèle métier").replace("Modèle d’entreprise", "Modèle métier")
        if re.search(r"\bsales\b", source, re.IGNORECASE) and re.search(r"\blogistics\b", source, re.IGNORECASE):
            result = result.replace("modèle commercial et logistique", "modèle des ventes et de la logistique")
            result = result.replace("modèle de vente et de logistique", "modèle des ventes et de la logistique")
            result = result.replace("workflow commercial et logistique", "workflow des ventes et de la logistique")
            result = result.replace("Workflow commercial et logistique", "Workflow des ventes et de la logistique")
        if re.search(r"\bbusiness\b", source, re.IGNORECASE):
            for wrong, right in (
                ("mesures commerciales", "mesures métier"),
                ("enregistrements commerciaux", "enregistrements métier"),
                ("enregistrement commercial", "enregistrement métier"),
                ("présentation commerciale", "présentation métier"),
                ("Présentation commerciale", "Présentation métier"),
            ):
                result = result.replace(wrong, right)
        if re.search(r"\borders?\b", source, re.IGNORECASE) and not re.search(
            r"\b(?:column order|in order|order by|order of|ordered|sort order|order-independent)\b", source, re.IGNORECASE
        ):
            result = result.replace("ordres", "commandes").replace("Ordres", "Commandes")
            result = re.sub(r"\bl'ordre\b", "la commande", result)
            result = result.replace("un ordre", "une commande").replace("Un ordre", "Une commande")
            result = result.replace("ordre", "commande").replace("Ordre", "Commande")
        if re.search(r"\bbusiness\b", source, re.IGNORECASE) and not re.search(r"\b(?:commercial|sales|commerce)\b", source, re.IGNORECASE):
            for wrong, right in (
                ("modèle économique", "modèle métier"),
                ("Modèle économique", "Modèle métier"),
                ("contrat commercial", "contrat métier"),
                ("contrats commerciaux", "contrats métier"),
                ("entité commerciale", "entité métier"),
                ("entités commerciales", "entités métier"),
                ("signification commerciale", "signification métier"),
                ("rapports commerciaux", "rapports métier"),
                ("résultats de l'entreprise", "résultats métier"),
                ("résultat de l'entreprise", "résultat métier"),
                ("Tableaux d'affaires", "Tables métier"),
                ("tableaux d'affaires", "tables métier"),
                ("Tables d'affaires", "Tables métier"),
                ("tables d'affaires", "tables métier"),
                ("flux de travail d'affaires", "flux de travail métier"),
                ("FLUX DE TRAVAIL D'AFFAIRES", "FLUX DE TRAVAIL MÉTIER"),
                ("modélisation commerciale", "modélisation métier"),
                ("modélisation économique", "modélisation métier"),
                ("données commerciales", "données métier"),
                ("enregistrements commerciaux", "enregistrements métier"),
                ("enregistrement commercial", "enregistrement métier"),
                ("résultats commerciaux", "résultats métier"),
                ("résultat commercial", "résultat métier"),
                ("tables commerciales", "tables métier"),
                ("tables commerciaux", "tables métier"),
                ("sources commerciales", "sources métier"),
                ("contrôles commerciaux", "contrôles métier"),
                ("workflow commercial", "workflow métier"),
                ("flux de travail commercial", "flux de travail métier"),
                ("besoins commerciaux", "besoins métier"),
                ("besoin commercial", "besoin métier"),
                ("besoin d'entreprise", "besoin métier"),
                ("besoins d'entreprise", "besoins métier"),
                ("données d'entreprise", "données métier"),
                ("flux de travail de l'entreprise", "flux de travail métier"),
                ("flux de travail d'entreprise", "flux de travail métier"),
            ):
                result = result.replace(wrong, right)
        result = result.replace("modèle économique", "modèle métier")
        # Validation (qualification) wording reads better than literal "qualification"
        if re.search(r"\bqualif", source, re.IGNORECASE):
            result = result.replace("qualifications", "validations").replace("Qualification", "Validation").replace("qualification", "validation")
        result = re.sub(r"\bc[ée]r[ée]ales?\b", "grain", result)
        result = result.replace("modèleorders", "modèle orders")
        result = re.sub(r"\brang[ée]es\b", "lignes", result)
        result = result.replace("mise en page", "disposition")
        result = result.replace(">Mesurer<", ">Mesure<")
        # Technical wording
        result = result.replace("simultanéité", "concurrence")
        result = result.replace("indemnités techniques", "limites techniques")
        result = result.replace("Cotisation annuelle", "Abonnement annuel")
        result = result.replace("Prix prévisible", "Tarification prévisible")
        result = result.replace("Prix en USD", "Tarifs en USD")
        result = result.replace("allocation mensuelle de données", "quota mensuel de données")
        result = result.replace("allocations de compte", "quotas de comptes")
        result = result.replace("allocation de compte", "quota de compte")
        result = result.replace("allocation de données", "quota de données")
        result = result.replace("allocations de données", "quotas de données")
        result = result.replace("allocations de support", "quotas de support")
        result = result.replace("harnais d'ingestion", "banc d'essai d'ingestion")
        result = result.replace("a été automatiquement récupérée", "s'est rétablie automatiquement")
        result = result.replace("sont automatiquement récupérés", "se rétablissent automatiquement")
        # Grain: French data-modeling wording
        result = result.replace("Le grain", "La granularité").replace("le grain", "la granularité")
        result = result.replace("du grain", "de la granularité").replace("au grain", "à la granularité")
        result = result.replace("un grain", "une granularité").replace("ce grain", "cette granularité")
        result = result.replace("son grain", "sa granularité").replace("leur grain", "leur granularité")
        result = re.sub(r"\bgrain\b", "granularité", result)
        # Translated interface labels
        result = result.replace("Current Gold", "Gold actuel").replace("Current Silver", "Silver actuel")
        result = result.replace("Current Sources", "Sources actuelles").replace("Current Raw", "Raw actuel")
        result = result.replace("Current Business rules", "Règles métier actuelles")
        result = result.replace("Current JSON reading editor", "Éditeur de lecture JSON actuel")
        # Imperative plan CTAs
        result = re.sub(
            r"\bExplorer (?:le |la |l['’])?(Starter|Team|Growth|Enterprise|Entreprise)\b",
            lambda m: "Explorez " + ("Enterprise" if m.group(1) == "Entreprise" else m.group(1)),
            result,
        )
        for plan in ("Starter", "Team", "Growth", "Enterprise"):
            result = result.replace(f"Explorer {plan}", f"Explorez {plan}")
            result = re.sub(rf"\bExplorez (?:le |la |l['’])?{plan}\b", f"Explorez {plan}", result)
        # Final agreement pass after the table-vocabulary replacement above
        result = re.sub(r"\b(ce|un|le|du|au) table\b", lambda m: {"ce": "cette", "un": "une", "le": "la", "du": "de la", "au": "à la"}[m.group(1)] + " table", result)
        result = result.replace("Nom du table", "Nom de la table").replace("nom du table", "nom de la table")
        result = result.replace("Current Gold → Data & SQL", "Gold actuel → Données et SQL")
        result = result.replace("Current Gold → Publication", "Gold actuel → Publication")
        result = result.replace("Current Silver → Run Silver", "Silver actuel → Exécuter Silver")
        result = result.replace("Current Gold", "Gold actuel").replace("Current Silver", "Silver actuel")
        result = result.replace("Current Sources", "Sources actuelles").replace("Current Raw", "Raw actuel")
        result = result.replace("Current Business rules", "Règles métier actuelles")
        result = result.replace("Current JSON reading editor", "Éditeur de lecture JSON actuel")
        # Final data-layer and plural agreement cleanup after table-vocabulary fixes
        result = re.sub(r"\bTableaux de (Gold|Silver|Raw)\b", r"Tables \1", result)
        result = re.sub(r"\btableaux de (Gold|Silver|Raw)\b", r"tables \1", result)
        result = re.sub(r"\b([Tt]ables?) de (Gold|Silver|Raw)\b", r"\1 \2", result)
        result = re.sub(r"\b([Tt]ables) (Gold|Silver|Raw) publiés\b", r"\1 \2 publiées", result)
        result = result.replace("grains explicites", "granularités explicites").replace("des grains", "des granularités")
        result = re.sub(r"\b([Tt]ables)\b([^.;]{0,70}?)\bpubliés\b", r"\1\2publiées", result)
        result = re.sub(r"\b([Tt]ables) ([^.;]{0,40}?) séparés\b", r"\1 \2 séparées", result)
        result = re.sub(r"\bCru\b", "Raw", result)
        result = result.replace("empreintes digitales", "empreintes numériques").replace("Empreintes digitales", "Empreintes numériques")
        result = result.replace("empreinte digitale", "empreinte numérique").replace("Empreinte digitale", "Empreinte numérique")
        result = result.replace("l'identifiant Gold run", "l'identifiant d'exécution Gold").replace("identifiant Gold run", "identifiant d'exécution Gold")
        result = result.replace("calques", "couches").replace("Calques", "Couches").replace("calque", "couche")
        result = result.replace("quotas de support et de plan", "quotas de forfait et de support")
        result = result.replace("Basé sur les prix annuels publiés", "D'après les prix annuels publiés")
        result = result.replace("quotas de données mensuelles indiquées", "quotas mensuels de données indiqués")
        result = result.replace("Vos données. Travailler pour vous.", "Vos données. Elles travaillent pour vous.")
        if re.search(r"\bconcurren", source, re.IGNORECASE):
            result = result.replace("flux de travail simultanés", "flux de travail concurrents")
            result = result.replace("simultanées", "concurrentes").replace("simultanés", "concurrents")
            result = result.replace("simultanée", "concurrente").replace("simultané", "concurrent")
        result = result.replace("allocations des tables source et Gold", "quotas de tables source et Gold")
        result = result.replace("Les allocations journalières et l'indemnité d'entretien", "Les quotas journaliers et la marge de maintenance")
        result = result.replace("LEANTRACE / OR PROVENANCE", "LEANTRACE / PROVENANCE GOLD")
        result = result.replace("une commission publiée sur", "la commission publiée sur")
        result = result.replace("l'ID de publication Gold", "l'identifiant de publication Gold")
        result = result.replace("ID de publication Gold", "identifiant de publication Gold")
        if re.search(r"\bEnterprise\b", source):
            result = result.replace("allocations d'entreprise", "quotas d'Enterprise")
            result = result.replace("allocation d'entreprise", "quota d'Enterprise")
            result = result.replace("Les quotas d'Enterprise sont précisées", "Les quotas d'Enterprise sont précisés")
        # Planification is feminine; fix determiners and adjectives left by generic replacements
        for wrong, right in (
            ("Le planification", "La planification"), ("le planification", "la planification"),
            ("Un planification", "Une planification"), ("un planification", "une planification"),
            ("Du planification", "De la planification"), ("du planification", "de la planification"),
            ("Au planification", "À la planification"), ("au planification", "à la planification"),
            ("Ce planification", "Cette planification"), ("ce planification", "cette planification"),
            ("Son planification", "Sa planification"), ("son planification", "sa planification"),
            ("d'un planification", "d'une planification"), ("D'un planification", "D'une planification"),
            ("planification actif", "planification active"),
            ("planification activé", "planification activée"),
            ("planification enregistré", "planification enregistrée"),
            ("planification configuré", "planification configurée"),
            ("planification publié", "planification publiée"),
            ("planification sélectionné", "planification sélectionnée"),
            ("planification enregistrée et activé", "planification enregistrée et activée"),
            ("planification modèle", "planification du modèle"),
            ("gère la publication ; il ne nécessite", "gère la publication ; elle ne nécessite"),
        ):
            result = result.replace(wrong, right)
        result = result.replace("l'quota", "le quota").replace("L'quota", "Le quota").replace("l’quota", "le quota")
        result = result.replace("quota de données mensuelle", "quota mensuel de données")
        result = result.replace("quota de données mensuel", "quota mensuel de données")
        result = result.replace("Actuel Nouvel onglet source", "Nouvel onglet source actuel")
        result = result.replace("l'exemple enregistré le plus grand", "l'exemple enregistré le plus complet")
        result = result.replace("un nouveau 24, 48 ou 72 heures", "une nouvelle durée de 24, 48 ou 72 heures")
        result = result.replace("une conversion entière pour", "une conversion en entier pour")
        for wrong, right in (
            ("; Les ", "; les "), ("; Le ", "; le "), ("; La ", "; la "),
            ("; Un ", "; un "), ("; Une ", "; une "), ("; Des ", "; des "),
            ("; Cette ", "; cette "), ("; Ce ", "; ce "),
        ):
            result = result.replace(wrong, right)
        result = result.replace("l'ID d'exécution", "l'identifiant d'exécution")
        result = result.replace("son ID d'exécution", "son identifiant d'exécution")
        result = result.replace("les ID d'exécution", "les identifiants d'exécution")
        result = result.replace("un ID de machine", "un identifiant de machine")
        result = result.replace("ID d'exécution", "identifiant d'exécution")
        # Final consistency fixes found in the coherence audit.
        for wrong, right in (
            ("liste verte", "liste d'autorisation"), ("Liste verte", "Liste d'autorisation"),
            ("liste blanche", "liste d'autorisation"), ("Liste blanche", "Liste d'autorisation"),
            ("; demander à LeanTrace", "; demandez à LeanTrace"),
            ("; vérifier les paramètres", "; vérifiez les paramètres"),
            ("Inspecter l'erreur", "Inspectez l'erreur"),
            ("Inspecter la relation", "Inspectez la relation"),
            ("; inspecter le nombre", "; inspectez le nombre"),
            ("Conserver l'historique", "Conservez l'historique"),
            ("Gold actuel synchronisé ; histoire incomplète", "Gold actuel synchronisé ; historique incomplet"),
            ("séances d’opérations", "sessions d’exploitation"),
            ("séances d'opérations", "sessions d'exploitation"),
            ("Ce que tu vois", "Ce que vous voyez"),
            ("quand tu auras fini", "quand vous aurez fini"),
            ("La validation exerce des flux de données", "La validation porte sur des flux de données"),
            ("Le flux de travail métier exerce les faits", "Le flux de travail métier teste les faits"),
            ("enregistrements professionnels", "enregistrements métier"),
            ("Il n'exerce pas de connecteurs réseau, de flux de messages ou d'espace de travail d'administrateur.", "Il ne couvre pas les connecteurs réseau, le flux de messages ni l'espace de travail administrateur."),
            ("examen mensuel des opérations", "revue mensuelle des opérations"),
        ):
            result = result.replace(wrong, right)
        if re.search(r"\brecords?\b", source, re.IGNORECASE):
            result = result.replace("disques Silver", "enregistrements Silver")
    elif lang == "ar":
        # Brand
        for variant in ("لينتراس", "لينتريس", "لينترايس"):
            result = result.replace(variant, "LeanTrace")
        result = result.replace("LEANTrace", "LEANTRACE")
        # Data layer names — always English product terms, including after
        # attached Arabic prefixes (و, ب, ل, ك...).
        for variant, name in (
            ("بالذهبية", "بـGold"), ("بالذهبي", "بـGold"), ("بالذهب", "بـGold"),
            ("للذهبية", "لـGold"), ("للذهبي", "لـGold"), ("للذهب", "لـGold"),
            ("والذهبية", "وGold"), ("والذهبي", "وGold"), ("والذهب", "وGold"),
            ("فالذهبية", "فـGold"), ("فالذهبي", "فـGold"), ("فالذهب", "فـGold"),
            ("كالذهبية", "كـGold"), ("كالذهبي", "كـGold"), ("كالذهب", "كـGold"),
            ("الذهبية", "Gold"), ("الذهبي", "Gold"), ("الذهب", "Gold"),
            ("بالفضية", "بـSilver"), ("بالفضي", "بـSilver"), ("بالفضة", "بـSilver"),
            ("للفضية", "لـSilver"), ("للفضي", "لـSilver"), ("للفضة", "لـSilver"),
            ("والفضية", "وSilver"), ("والفضي", "وSilver"), ("والفضة", "وSilver"),
            ("فالفضية", "فـSilver"), ("فالفضي", "فـSilver"), ("فالفضة", "فـSilver"),
            ("كالفضية", "كـSilver"), ("كالفضي", "كـSilver"), ("كالفضة", "كـSilver"),
            ("الفضية", "Silver"), ("الفضي", "Silver"), ("الفضة", "Silver"),
            ("بالخام", "بـRaw"), ("للخام", "لـRaw"), ("والخام", "وRaw"),
            ("فالخام", "فـRaw"), ("كالخام", "كـRaw"), ("الخام", "Raw"),
        ):
            result = result.replace(variant, name)
        result = re.sub(r"(?<![\u0621-\u064a])ذهبي(?:ة|ًا)?(?![\u0621-\u064a])", "Gold", result)
        result = re.sub(r"(?<![\u0621-\u064a])فضي(?:ة|ًا)?(?![\u0621-\u064a])", "Silver", result)
        result = re.sub(r"(?<![\u0621-\u064a])خام(?:ًا)?(?![\u0621-\u064a])", "Raw", result)
        result = re.sub(r"الطبقات الأولية", "طبقات Raw", result)
        result = re.sub(r"المدخلات الأولية", "مدخلات Raw", result)
        result = re.sub(r"استقبالًا أوليًا", "استقبال Raw", result)
        result = result.replace("المواد الخام", "بيانات Raw")
        # "table" is a data table here, not a piece of furniture.
        result = result.replace("طاولات", "جداول").replace("طاولة", "جدول")
        # Orders are business records here ("أوامر" means commands).
        if re.search(r"\borders?\b", source, re.IGNORECASE) and not re.search(r"\bcommands?\b", source, re.IGNORECASE):
            for wrong, right in (
                ("بالأوامر", "بالطلبات"), ("للأوامر", "للطلبات"),
                ("الأوامر", "الطلبات"), ("أوامر", "طلبات"), ("أمر", "طلب"),
            ):
                result = result.replace(wrong, right)
        # Plan names — product labels kept in English when the source names a plan.
        if re.search(r"\bStarter\b", source):
            result = _replace_plan_forms(result, "Starter", [
                ("للمبتدئين", "لـStarter"), ("بالمبتدئين", "بـStarter"), ("والمبتدئين", "وStarter"),
                ("فالمبتدئين", "فـStarter"), ("المبتدئين", "Starter"),
                ("للمبتدئ", "لـStarter"), ("بالمبتدئ", "بـStarter"), ("والمبتدئ", "وStarter"),
                ("فالمبتدئ", "فـStarter"), ("المبتدئ", "Starter"),
            ])
        if re.search(r"\bTeam\b", source):
            result = _replace_plan_forms(result, "Team", [
                ("للفريق", "لـTeam"), ("بالفريق", "بـTeam"), ("والفريق", "وTeam"),
                ("فالفريق", "فـTeam"), ("كالفريق", "كـTeam"), ("الفريق", "Team"),
            ])
            result = re.sub(r"(?<![\u0621-\u064a])فريق(?![\u0621-\u064a])", "Team", result)
        if re.search(r"\bGrowth\b", source):
            result = _replace_plan_forms(result, "Growth", [
                ("للنمو", "لـGrowth"), ("بالنمو", "بـGrowth"), ("والنمو", "وGrowth"),
                ("فالنمو", "فـGrowth"), ("كالنمو", "كـGrowth"), ("النمو", "Growth"),
            ])
            result = re.sub(r"(?<![\u0621-\u064a])نمو(?![\u0621-\u064a])", "Growth", result)
        if re.search(r"\bEnterprise\b", source, re.IGNORECASE):
            result = _replace_plan_forms(result, "Enterprise", [
                ("للمؤسسة", "لـEnterprise"), ("بالمؤسسة", "بـEnterprise"), ("والمؤسسة", "وEnterprise"),
                ("فالمؤسسة", "فـEnterprise"), ("كالمؤسسة", "كـEnterprise"), ("المؤسسة", "Enterprise"),
                ("للمؤسسات", "لـEnterprise"), ("بالمؤسسات", "بـEnterprise"), ("والمؤسسات", "وEnterprise"),
                ("فالمؤسسات", "فـEnterprise"), ("كالمؤسسات", "كـEnterprise"), ("المؤسسات", "Enterprise"),
            ])
        # Technical terms
        result = result.replace("لذكاء الأعمال", "لـBI")
        result = re.sub(r"ذكاء الأعمال(?![\u0621-\u064a])", "BI", result)
        result = re.sub(r"إدارة علاقات العملاء(?![\u0621-\u064a])", "CRM", result)
        result = re.sub(r"اتصال إدارة علاقات العملاء", "اتصال CRM", result)
        result = re.sub(r"واجهات برمجة التطبيقات", "واجهات API", result)
        result = re.sub(r"واجهة برمجة التطبيقات", "API", result)
        result = re.sub(r"واجهات برمجة تطبيقات", "واجهات API", result)
        # Tableau the BI tool (not a dashboard, which stays "لوحة").
        if "Tableau" in source:
            result = result.replace("التابلوه", "Tableau").replace("تابلوه", "Tableau")
            result = result.replace("لوحة توضح", "عرض Tableau يوضح")
            result = result.replace("اللوحة", "Tableau")
            result = re.sub(r"(?<![\u0621-\u064a])لوحة(?![\u0621-\u064a])", "Tableau", result)
        result = result.replace("Tableau Tableau", "Tableau")
        # Other brands
        result = result.replace("اليوتيوب", "YouTube")
        result = result.replace("يوتيوب", "YouTube")
        result = result.replace("جيث هب", "GitHub")
        result = result.replace("جيثهاب", "GitHub")
        result = result.replace("لينكد إن", "LinkedIn")
        # Deduplicate acronyms repeated in parentheses by machine translation.
        for acronym in ("BI", "CRM", "API", "APIs", "SQL", "Raw", "Silver", "Gold"):
            result = result.replace(f"{acronym} ({acronym})", acronym)
        # Grammar and mistranslation cleanups found in the generated pages
        result = result.replace("الحبوب", "grain").replace("حبوب", "grain")
        result = result.replace("المجلة", "السجل").replace("مجلة", "سجل")
        result = result.replace("التذكرة", "طلب الدعم").replace("تذكرة", "طلب دعم")
        result = result.replace("بصمات الأصابع", "بصمات").replace("بصمة الإصبع", "بصمة")
        result = result.replace("بصمات الرقمية", "بصمات رقمية")
        result = result.replace("بصمة إصبعه", "بصمته")
        result = result.replace("بالابتلاع", "بالاستيعاب").replace("الابتلاع", "الاستيعاب")
        result = result.replace("لابتلاع", "لاستيعاب").replace("ابتلاع", "استيعاب")
        result = result.replace("بالشيكات", "بالفحوصات").replace("الشيكات", "الفحوصات")
        result = result.replace("شيكات", "فحوصات")
        result = result.replace("باللون Silver", "في Silver").replace("باللون Gold", "في Gold")
        result = result.replace("باللون Raw", "في Raw")
        result = result.replace("اللجنة", "العمولة")
        result = result.replace("الملاحة الرئيسية", "التنقل الرئيسي")
        result = result.replace("الورقة التقنية", "المذكرة التقنية")
        result = result.replace("الورقة الهندسية", "المذكرة التقنية")
        result = result.replace("المستند الهندسي", "المذكرة التقنية")
        # Sandbox and quarantine wording
        for wrong in ("صندوق الحماية", "صندوق حماية", "صندوق الرمل", "وضع الحماية"):
            result = result.replace(wrong, "البيئة التجريبية")
        result = result.replace("الحجر الصحي", "العزل")
        # Security: masked means hidden, and negations must stay explicit
        for wrong in ("مقنّعة", "مقنّع", "مقنعة", "مقنع"):
            result = result.replace(wrong, "مخفية" if wrong.endswith("ة") else "مخفي")
        if re.search(r"\b(?:masked|hidden|obscured)\b", source, re.IGNORECASE):
            result = result.replace("غير واضحة", "مخفية").replace("غير واضح", "مخفي")
        result = result.replace("يتم عرض أية سجلات تجارية", "لا يتم عرض أي سجلات أعمال")
        result = result.replace("سجلات تجارية", "سجلات أعمال").replace("السجلات التجارية", "سجلات الأعمال")
        result = result.replace("التقاطات", "لقطات")
        # Billing wording
        result = result.replace("يتم إصدار فاتورة بها", "تُفوتر")
        result = result.replace("يتم إصدار الفاتورة", "تُفوتر")
        result = result.replace("تتم محاسبة الاشتراكات", "تُفوتر الاشتراكات")
        result = result.replace("تتم محاسبة", "تُفوتر")
        result = result.replace("اقتباس مخصص", "عرض سعر مخصص")
        # Allowlist
        result = result.replace("القائمة المسموح بها لعنوان IP", "قائمة عناوين IP المسموح بها")
        result = result.replace("القائمة المسموح بها للشبكة", "قائمة عناوين الشبكة المسموح بها")
        result = result.replace("مراجعة القائمة المسموح بها", "مراجعة قائمة العناوين المسموح بها")
        # Run (not "tour") when the English source talks about runs
        if re.search(r"\bruns?\b", source, re.IGNORECASE):
            for wrong, right in (
                ("الجولة Silver الأولية", "تشغيل Silver الأولي"),
                ("الجولة Silver المجدولة التالية", "تشغيل Silver المجدول التالي"),
                ("الجولة Silver التالية المجدولة", "تشغيل Silver المجدول التالي"),
                ("من الجولة Silver", "من تشغيل Silver"),
                ("لكل جولة Silver", "لكل تشغيل Silver"),
                ("المدى Silver", "تشغيل Silver"),
                ("جولات مجدولة", "عمليات تشغيل مجدولة"),
                ("الجولة", "التشغيل"), ("جولة", "تشغيل"), ("جولات", "عمليات تشغيل"),
            ):
                result = result.replace(wrong, right)
        # Schedules are timing plans, not data tables
        if re.search(r"\bschedul", source, re.IGNORECASE):
            for wrong, right in (
                ("اترك الجدول نشطًا", "اترك الجدولة نشطة"),
                ("أحداث الجدول Silver", "أحداث جدولة Silver"),
                ("الجدول Gold الممكّن", "جدولة Gold المفعّلة"),
                ("تحديث الجدول Gold", "تحديث Gold"),
                ("جدول الجدول التالي", "جدولة الجدول التالي"),
                ("المجموعة وSilver لهما جداول منفصلة", "للاستقبال وSilver جدولان زمنيان منفصلان"),
                ("جداول منفصلة", "جداول زمنية منفصلة"),
                ("الجدول المحفوظ", "الجدولة المحفوظة"),
                ("تمكين الجدول", "تمكين الجدولة"),
                ("جداول النماذج", "جداول النماذج الزمنية"),
                ("جداول المصدر", "جداول المصدر الزمنية"),
                ("جداولك", "جداولك الزمنية"),
                ("جدول نشر مدته", "جدولة نشر مدتها"),
                ("جدول النشر", "جدولة النشر"),
                ("جدول نشر النموذج", "جدولة نشر النموذج"),
                ("جدول النموذج الخاص به", "جدولة النموذج الخاص به"),
                ("جدول تلقائي", "جدولة تلقائية"),
                ("جدول المعالجة", "جدولة المعالجة"),
                ("جمع الجدول الزمني", "جدولة الاستقبال"),
                ("جدولة منشور جدول واحد", "جدولة نشر جدول واحد"),
                ("جدول SQL المفرد", "جدولة الجدول المفرد SQL"),
                ("وفقًا للجدول المحفوظ", "وفقًا للجدولة المحفوظة"),
                ("الجدول المحفوظ", "الجدولة المحفوظة"),
                ("محرر الجدول الزمني الحالي", "محرر الجدولة الحالي"),
                ("في الموعد المحدد", "وفقًا للجدولة"),
                ("الجدول الزمني المحفوظ والممكّن", "الجدولة المحفوظة والمفعّلة"),
                ("جداول الاستخراج", "جداول الاستخراج الزمنية"),
                ("حالة الجدول الزمني", "حالة الجدولة"),
            ):
                result = result.replace(wrong, right)
        result = result.replace("جدول نشر", "جدولة نشر").replace("جدولة النشر", "جدولة النشر")
        # Qualification reads as a validation exercise, not an eligible person
        if re.search(r"\bqualif", source, re.IGNORECASE):
            for wrong, right in (
                ("مؤهلًا منفصلاً", "اختبار تحقق منفصلًا"),
                ("قام التأهيل", "نفّذ اختبار التحقق"),
                ("يمارس التأهيل", "يمارس اختبار التحقق"),
                ("هذا المؤهل الوظيفي", "اختبار التحقق الوظيفي هذا"),
                ("المؤهلات الوظيفية", "التحقق الوظيفي"),
                ("المؤهل الوظيفي", "اختبار التحقق الوظيفي"),
                ("مؤهل CRM المسجل", "اختبار تحقق CRM المسجل"),
                ("مؤهل تم التحقق منه", "اختبار تحقق موثّق"),
                ("يغطي مؤهل سير العمل", "يغطي اختبار تحقق سير العمل"),
                ("التأهيل المباشر", "اختبار التحقق المباشر"),
                ("التأهيل المنفصل", "اختبار التحقق المنفصل"),
                ("نطاق التأهيل", "نطاق التحقق"),
                ("تقرير التأهيل", "تقرير التحقق"),
                ("فترة التأهيل", "فترة التحقق"),
                ("التأهيل الشامل", "التحقق الشامل"),
                ("ملخص مؤهلات CRM", "ملخص تحقق CRM"),
                ("تجربتان للتأهيل السحابي", "اختبارا تحقق سحابي"),
                ("تقرير تأهيل", "تقرير تحقق"),
                ("تأهيل سير العمل", "اختبار تحقق سير العمل"),
                ("تأهيل سحابي", "اختبار تحقق سحابي"),
                ("في تدريب مدته", "في اختبار تحقق مدته"),
                ("التأهيل", "التحقق"),
                ("مؤهل", "اختبار تحقق"),
                ("تأهيل", "اختبار تحقق"),
            ):
                result = result.replace(wrong, right)
        # Collection (ingestion) versus dataset/aggregation
        if re.search(r"\bcollect", source, re.IGNORECASE) and not re.search(r"\b(?:aggregat\w*|group\w*|array|collection\.item)\b", source, re.IGNORECASE):
            for wrong, right in (
                ("قدرة التحمل على التجميع", "قدرة تحمّل الاستقبال"),
                ("تجربة التجميع", "تجربة الاستقبال"),
                ("التجميع", "الاستقبال"),
                ("تجربة المجموعة", "تجربة الاستقبال"),
                ("من المجموعة", "من الاستقبال"),
                ("المجموعة وSilver", "الاستقبال وSilver"),
                ("تجميع", "استقبال"),
            ):
                result = result.replace(wrong, right)
        # Grain and measures
        result = result.replace("الحفاظ على grain كل حقيقة", "الحفاظ على مستوى تفصيل كل حقيقة")
        result = result.replace("grain مميزة", "مستوى تفصيل مميز")
        result = result.replace("grain", "مستوى التفصيل")
        result = result.replace("تفاصيل كل حقيقة", "مستوى تفصيل كل حقيقة")
        if re.search(r"\bmeasures?\b", source, re.IGNORECASE) and not re.search(r"\bmeasurements?\b", source, re.IGNORECASE):
            result = result.replace("التدابير التجارية", "مقاييس الأعمال")
            result = result.replace("التدابير", "المقاييس")
            result = result.replace("القياسات المحسوبة", "المقاييس المحسوبة")
        result = result.replace("علاقات واضحة ومحددة", "علاقات متحقق منها")
        # Identifier wording and Latin "grain"
        result = result.replace("تشغيل المعرف", "معرّف التشغيل")
        result = result.replace("وتشغيل المعرف", "ومعرّف التشغيل")
        result = result.replace("Orders_by_region", "orders_by_region").replace("Orders_json", "orders_json")
        result = result.replace("Current Gold → Data & SQL", "Gold الحالي → البيانات وSQL")
        result = result.replace("Current Gold → Models", "Gold الحالي → النماذج")
        result = result.replace("Current Gold → Publication", "Gold الحالي → النشر")
        result = result.replace("Current Silver → Run Silver", "Silver الحالي → تشغيل Silver")
        result = result.replace("Current Silver", "Silver الحالي")
        result = result.replace("Current Gold", "Gold الحالي")
        result = result.replace("Current Sources", "المصادر الحالية")
        result = result.replace("Current Raw", "Raw الحالي")
        result = result.replace("Current Monitoring", "المراقبة الحالية")
        result = re.sub(r"\bOrders_([a-z_]+)\b", r"orders_\1", result)
        if re.search(r"\badmin", source, re.IGNORECASE):
            result = result.replace("مشرفين", "مسؤولين").replace("المشرفين", "المسؤولين")
            result = result.replace("مشرفان", "مسؤولان").replace("مشرفًا", "مسؤولًا")
            result = result.replace("المشرف", "المسؤول")
        result = result.replace("أربعة أرقام قياسية", "أربعة سجلات")
        result = result.replace("Silver الحالية", "Silver الحالي")
        result = result.replace("ومستوى التفصيل واضحة", "ومستويات التفصيل واضحة")
        result = result.replace("نموذج ملخص الطلبات المحفوظة", "نموذج ملخص الطلبات المحفوظ")
        result = result.replace("تم اتباع محطتي توقف لميزانية الذاكرة تم تكوينهما بواسطة الاسترداد التلقائي", "أعقب توقفين مُهيّأين لميزانية الذاكرة استرداد تلقائي")
        if re.search(r"\bintegrity\b", source, re.IGNORECASE) and not re.search(r"\bintegrat", source, re.IGNORECASE):
            result = result.replace("النزاهة", "السلامة").replace("التكامل", "السلامة")
            result = result.replace("سلامة Raw", "سلامة Raw")
        result = result.replace("أخطاء النزاهة صفر", "صفر أخطاء في السلامة")
        result = result.replace("أخطاء النزاهة", "أخطاء السلامة").replace("النزاهة Raw", "سلامة Raw")
        if re.search(r"\b(?:allowances?|allocations?)\b", source, re.IGNORECASE):
            result = result.replace("البدلات", "الحصص").replace("بدلات", "حصص")
            result = re.sub(r"(?<![\u0621-\u064a])بدل(?![\u0621-\u064a])", "حصة", result)
            result = result.replace("حصة البيانات الشهري", "حصة البيانات الشهرية")
            result = result.replace("حصة مشتق من", "حصة مشتقة من")
        if re.search(r"\bblur", source, re.IGNORECASE):
            result = result.replace("غير واضحة", "مموّهة").replace("غير واضح", "مموّه")
        result = result.replace("صندوق رمل", "البيئة التجريبية")
        result = result.replace("البيئة التجريبية القابل للتشغيل هو", "البيئة التجريبية القابلة للتشغيل هي")
        result = result.replace("مستوى التفصيل المقصودة", "مستوى التفصيل المقصود")
        result = result.replace("41.533", "41,533").replace("7469", "7,469").replace("7074", "7,074")
        # Keep the source's thousands separators in numeric values.
        if not re.search(r"\b\d{1,3}(?:\.\d{3})+\b", source):
            result = re.sub(
                r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?![\d.,])",
                lambda m: m.group(1).replace(".", ","),
                result,
            )
        for token in sorted(set(re.findall(r"\d{1,3}(?:,\d{3})+", source)), key=len, reverse=True):
            digits = token.replace(",", "")
            result = re.sub(r"(?<![\d.,])" + digits + r"(?![\d.,])", token, result)
        result = result.replace("تفاصيل واضحة", "مستوى تفصيل واضح")
        if re.search(r"\bschedul", source, re.IGNORECASE):
            result = result.replace("الجدول الزمني", "الجدولة").replace("جدول زمني", "جدولة")
            result = result.replace("بجدوله التلقائي", "بجدولته التلقائية")
            result = result.replace("جدولة نموذج", "جدولة النموذج")
            for wrong, right in (
                ("الجداول الزمنية المصدر", "جداول المصدر الزمنية"),
                ("أحداث الجدولة المصدر", "أحداث جدولة المصدر"),
                ("نشرت الجدول Gold", "نشرت جدولة Gold"),
                ("نشر الجدول Gold", "نشر جدولة Gold"),
                ("تم تنفيذ جداول المصدر الزمنية استقبالًا Raw", "نفّذت جداول المصدر الزمنية استقبال Raw"),
                ("حالة الجدول الزمني", "حالة الجدولة"),
                ("جدول المواعيد", "الجدولة"),
            ):
                result = result.replace(wrong, right)
        if re.search(r"\borders?\b", source, re.IGNORECASE) and not re.search(r"\bcommands?\b", source, re.IGNORECASE):
            result = re.sub(r"الترتيب (\d+)", r"الطلب \1", result)
        result = result.replace("Gold الحالي متزامن. التاريخ غير مكتمل", "Gold الحالي متزامن؛ التاريخ غير مكتمل")
    return result
class SiteHTMLParser(HTMLParser):
    """Parse, translate and serialize one page without a third-party dependency."""

    def __init__(self, lang: str, translations: dict[str, str], collect_only: bool = False):
        super().__init__(convert_charrefs=True)
        self.lang = lang
        self.translations = translations
        self.collect_only = collect_only
        self.collected: set[str] = set()
        self.tag_stack: list[str] = []
        self.script_types: list[str | None] = []
        self.output: list[str] = []

    def translate(self, value: str) -> str:
        if not needs_translation(value):
            return value
        if self.collect_only:
            self.collected.add(value)
            return value
        # A reviewed entry keyed "page.html::text" fixes a fragment whose
        # grammar depends on its neighbours (articles before links).
        page_specific = REVIEWED_TRANSLATIONS.get(self.lang, {}).get(f"{getattr(self, 'current_page', '')}::{value}")
        if page_specific:
            return page_specific
        return polish_translation(value, self.translations.get(value, value), self.lang)

    def collect_json_strings(self, value):
        if isinstance(value, dict):
            for child in value.values():
                self.collect_json_strings(child)
        elif isinstance(value, list):
            for child in value:
                self.collect_json_strings(child)
        elif isinstance(value, str):
            if needs_translation(value) and not value.startswith(("http://", "https://", "mailto:", "tel:")):
                self.collected.add(value)

    def transform_json_string(self, value: str) -> str:
        if value.startswith(("http://", "https://", "mailto:", "tel:")):
            if value.startswith("https://leantrace.org"):
                parsed = urllib.parse.urlsplit(value)
                path = parsed.path
                if path in ("", "/"):
                    localized_path = f"/{self.lang}/" if self.lang != "en" else "/"
                elif path.endswith(".html"):
                    localized_path = f"/{self.lang}{path}" if self.lang != "en" else path
                else:
                    localized_path = path
                return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, localized_path, parsed.query, parsed.fragment))
            return value
        return self.translate(value)

    def transform_json(self, value):
        if isinstance(value, dict):
            return {
                key: (child if key in JSON_TECHNICAL_KEYS else self.transform_json(child))
                for key, child in value.items()
            }
        if isinstance(value, list):
            return [self.transform_json(child) for child in value]
        if isinstance(value, str):
            return self.transform_json_string(value)
        return value

    def localized_asset(self, value: str) -> str:
        if value.startswith(EXTERNAL_PREFIXES) or value.startswith(("#", "../")):
            return value
        split = urllib.parse.urlsplit(value)
        path = urllib.parse.unquote(split.path)
        if path in ("", "./", "/"):
            return "index.html" + (f"?{split.query}" if split.query else "") + (f"#{split.fragment}" if split.fragment else "")
        suffix = ""
        if split.query:
            suffix += f"?{split.query}"
        if split.fragment:
            suffix += f"#{split.fragment}"
        stem = Path(path)
        if self.lang == "en":
            return value
        if stem.suffix.lower() in ASSET_EXTENSIONS or path.startswith(("guide-images/", "guide-examples/", "evidence/")):
            return "../" + path.lstrip("./") + suffix
        # Page links stay in the language directory.
        filename = path.lstrip("./")
        return filename + suffix

    def canonical_attr(self, attrs: list[tuple[str, str | None]]) -> str | None:
        values = {name.lower(): value for name, value in attrs}
        return canonical_url(self.lang, self.current_page) if values.get("rel") == "canonical" else None

    def transform_attrs(self, tag: str, attrs: list[tuple[str, str | None]]) -> list[tuple[str, str | None]]:
        canonical = self.canonical_attr(attrs)
        transformed: list[tuple[str, str | None]] = []
        for name, value in attrs:
            lowered = name.lower()
            if canonical is not None and lowered == "href":
                transformed.append((name, canonical))
                continue
            if value is None:
                transformed.append((name, value))
                continue
            if lowered in ("href", "src", "poster"):
                transformed.append((name, self.localized_asset(value)))
            elif lowered in TRANSLATABLE_ATTRS:
                transformed.append((name, self.translate(value)))
            elif tag == "meta" and lowered == "content":
                values = {key.lower(): item for key, item in attrs}
                meta_name = (values.get("name") or values.get("property") or "").lower()
                if meta_name in {"description", "og:description", "og:title", "twitter:description"}:
                    transformed.append((name, self.translate(value)))
                else:
                    transformed.append((name, value))
            else:
                transformed.append((name, value))
        return transformed

    def format_start_tag(self, tag: str, attrs: list[tuple[str, str | None]], self_closing: bool = False) -> str:
        parts = ["<" + tag]
        for name, value in attrs:
            if value is None:
                parts.append(" " + name)
            else:
                parts.append(f' {name}="{html.escape(value, quote=True)}"')
        parts.append("/>" if self_closing and tag not in VOID_TAGS else ">")
        return "".join(parts)

    def handle_starttag(self, tag, attrs):
        attrs = list(attrs)
        if tag == "html":
            attrs = [("lang", self.lang)] + [(name, value) for name, value in attrs if name != "lang"]
            if self.lang == "ar":
                attrs.append(("dir", "rtl"))
        transformed = self.transform_attrs(tag, attrs)
        if not self.collect_only:
            self.output.append(self.format_start_tag(tag, transformed))
        self.tag_stack.append(tag)
        if tag == "script":
            values = {name.lower(): value for name, value in attrs}
            self.script_types.append((values.get("type") or "").lower())
        else:
            self.script_types.append(None)

    def handle_startendtag(self, tag, attrs):
        attrs = list(attrs)
        transformed = self.transform_attrs(tag, attrs)
        if not self.collect_only:
            self.output.append(self.format_start_tag(tag, transformed, self_closing=True))

    def handle_endtag(self, tag):
        if not self.collect_only and tag not in VOID_TAGS:
            self.output.append(f"</{tag}>")
        if self.tag_stack and self.tag_stack[-1] == tag:
            self.tag_stack.pop()
            if len(self.script_types) == len(self.tag_stack) + 1:
                self.script_types.pop()

    def handle_data(self, data):
        inside_excluded = any(tag in EXCLUDED_TEXT_TAGS for tag in self.tag_stack)
        script_json = bool(self.tag_stack and self.tag_stack[-1] == "script" and self.script_types and self.script_types[-1] == "application/ld+json")
        if script_json:
            if self.collect_only:
                try:
                    self.collect_json_strings(json.loads(data))
                except json.JSONDecodeError:
                    pass
                return
            try:
                document = json.loads(data)
                transformed = self.transform_json(document)
                serialized = json.dumps(transformed, ensure_ascii=False, indent=2)
                self.output.append(serialized)
            except json.JSONDecodeError:
                self.output.append(data)
            return
        if inside_excluded:
            if not self.collect_only:
                self.output.append(data)
            return
        stripped = " ".join(data.split())
        if not stripped:
            if not self.collect_only:
                self.output.append(data)
            return
        translated = self.translate(stripped)
        if self.collect_only:
            return
        leading = data[:len(data) - len(data.lstrip())]
        trailing = data[len(data.rstrip()):]
        self.output.append(leading + translated + trailing)

    def handle_entityref(self, name):
        if not self.collect_only:
            self.output.append(f"&{name};")

    def handle_charref(self, name):
        if not self.collect_only:
            self.output.append(f"&{name};")

    def handle_comment(self, data):
        if not self.collect_only:
            self.output.append(f"<!--{data}-->")

    def handle_decl(self, decl):
        if not self.collect_only:
            self.output.append(f"<!{decl}>")

    def handle_pi(self, data):
        if not self.collect_only:
            self.output.append(f"<?{data}>")


class PageParser(SiteHTMLParser):
    def __init__(self, lang: str, translations: dict[str, str], page_file: str, collect_only: bool = False):
        super().__init__(lang, translations, collect_only)
        self.current_page = page_file


class TranslationCache:
    def __init__(self, lang: str):
        self.lang = lang
        self.path = SCRIPT_DIR / f"translations-{lang}.json"
        if self.path.exists():
            self.values = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            self.values = {}

    def save(self):
        self.path.write_text(json.dumps(self.values, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @staticmethod
    def fetch_batch(lang: str, numbered: list[tuple[int, str]]) -> dict[int, str]:
        payload = "\n".join(f"{index}| {text}" for index, text in numbered)
        quoted = urllib.parse.quote(payload)
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl={lang}&dt=t&q={quoted}"
        result = subprocess.run(
            ["curl", "-fsSL", "--max-time", "45", url],
            check=True, capture_output=True, text=True, timeout=60,
        )
        payload_json = json.loads(result.stdout)
        translated_text = "".join(part[0] for part in payload_json[0] if part and part[0])
        lines = translated_text.splitlines()
        parsed: dict[int, str] = {}
        for line in lines:
            match = re.match(r"^(\d+)\|\s?(.*)$", line)
            if match:
                parsed[int(match.group(1))] = match.group(2).strip()
        return parsed

    def ensure(self, strings: list[str]):
        missing = sorted({value for value in strings if needs_translation(value) and value not in self.values})
        if not missing:
            return
        print(f"  translating {len(missing)} new strings into {self.lang}")
        batch: list[tuple[int, str]] = []
        batch_chars = 0
        for index, value in enumerate(missing, 1):
            batch.append((index, value))
            batch_chars += len(value) + 12
            if len(batch) >= 40 or batch_chars >= 2500:
                self._run_batch(batch)
                batch = []
                batch_chars = 0
                time.sleep(0.15)
        if batch:
            self._run_batch(batch)
        self.save()

    def _run_batch(self, batch: list[tuple[int, str]]):
        expected = {index: text for index, text in batch}
        try:
            parsed = self.fetch_batch(self.lang, batch)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError, IndexError):
            parsed = {}
        for index, source in expected.items():
            translation = parsed.get(index)
            if translation:
                self.values[source] = translation
                continue
            try:
                single = self.fetch_batch(self.lang, [(1, source)])
                fetched = single.get(1)
            except Exception:
                fetched = None
            # Never cache the English source as its own translation: a failed
            # fetch (429 rate limit) must stay a cache miss so the next run
            # retries it instead of freezing English text into the pages.
            if fetched and fetched != source:
                self.values[source] = fetched
        self.save()


def _remove_div_block(html_text: str, opening: str) -> str:
    """Supprime chaque bloc <div> commençant par `opening` (fermeture équilibrée)."""
    while True:
        start = html_text.find(opening)
        if start == -1:
            return html_text
        pos = html_text.find(">", start) + 1
        depth = 1
        end = None
        for match in re.finditer(r"<div\b|</div\s*>", html_text[pos:]):
            depth += 1 if match.group(0).startswith("<div") else -1
            if depth == 0:
                end = pos + match.end()
                break
        if end is None:
            return html_text
        while end < len(html_text) and html_text[end] in " \t\r\n":
            end += 1
        html_text = html_text[:start] + html_text[end:]


def inject_language_chrome(html_text: str, page: str, lang: str) -> str:
    """Keep the brand on the left and group the language switcher with Menu.

    The header is rebuilt from the existing brand link and menu button so
    regeneration converges to the same markup instead of stacking wrappers.
    """
    header_match = re.search(r"<header>([\s\S]*?)</header>", html_text)
    if header_match:
        inner = header_match.group(1)
        brand_match = re.search(r'<a class="brand"[\s\S]*?</a>', inner)
        menu_match = re.search(r'<button class="menu-trigger"[\s\S]*?</button>', inner)
        if brand_match and menu_match:
            brand = brand_match.group(0).strip()
            switcher = "\n".join(
                "      " + line
                for line in SWITCHER_MARKUP.format(page=page, label=language_label(lang)).splitlines()
            )
            menu_lines = [line.strip() for line in menu_match.group(0).splitlines()]
            menu = ("\n      ").join(menu_lines)
            header = (
                "<header>\n"
                f"    {brand}\n"
                '    <div class="header-end">\n'
                f"{switcher}\n"
                f"      {menu}\n"
                "    </div>\n"
                "  </header>"
            )
            html_text = html_text[:header_match.start()] + header + html_text[header_match.end():]
    asset_prefix = "" if lang == "en" else "../"
    head_assets = (
        f'  <link rel="stylesheet" href="{asset_prefix}lang-switcher.css">\n'
        f'  <script src="{asset_prefix}lang-switcher.js" defer></script>\n'
    )
    if "lang-switcher.css" not in html_text:
        html_text = html_text.replace("</head>", head_assets + "</head>", 1)
    hreflang = "\n".join(
        f'  <link rel="alternate" hreflang="{code}" href="{canonical_url(code, page + ".html")}">'
        for code in ("en", "fr", "ar")
    ) + f'\n  <link rel="alternate" hreflang="x-default" href="{canonical_url("en", page + ".html")}">'
    if 'hreflang="fr"' not in html_text:
        html_text = html_text.replace("</head>", hreflang + "\n</head>", 1)
    if lang == "ar" and "Noto+Sans+Arabic" not in html_text:
        html_text = html_text.replace("</head>", ARABIC_FONT_HEAD + "\n</head>", 1)
    return html_text

def parse_page(page_file: str, lang: str, translations: dict[str, str], collect_only: bool = False) -> tuple[str, set[str]]:
    source = (ROOT / page_file).read_text(encoding="utf-8")
    page_name = next(name for file, name in PAGES if file == page_file)
    prepared = inject_language_chrome(source, page_name, lang)
    parser = PageParser(lang, translations, page_file, collect_only)
    parser.feed(prepared)
    parser.close()
    generated = "".join(parser.output)
    generated = re.sub(r"\n{3,}", "\n\n", generated)
    generated = re.sub(r"[ \t]+\n", "\n", generated)
    return generated, parser.collected


def write_english_switchers():
    for page_file, page_name in PAGES:
        source_path = ROOT / page_file
        source = source_path.read_text(encoding="utf-8")
        updated = inject_language_chrome(source, page_name, "en")
        if updated != source:
            source_path.write_text(updated, encoding="utf-8")


def write_sitemap():
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    priorities = {
        "index.html": "1.0", "solution.html": "0.9", "demo.html": "0.9",
        "verified-behavior.html": "0.8", "engineering.html": "0.8",
        "sandbox.html": "0.8", "user-guide.html": "0.8",
        "getting-started.html": "0.8", "pricing.html": "0.8",
        "about.html": "0.7", "faq.html": "0.7", "build-or-buy.html": "0.7",
        "contact.html": "0.6", "partners.html": "0.6", "policies.html": "0.4",
    }
    for page_file, _ in PAGES:
        priority = priorities.get(page_file, "0.5")
        alternates = "\n".join(
            f'    <xhtml:link rel="alternate" hreflang="{lang}" href="{canonical_url(lang, page_file)}"/>'
            for lang in ("en", "fr", "ar")
        ) + f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{canonical_url("en", page_file)}"/>'
        lines.append(
            "  <url>\n"
            f"    <loc>{canonical_url('en', page_file)}</loc>\n"
            f"{alternates}\n"
            f"    <priority>{priority}</priority>\n"
            "  </url>"
        )
        for lang in ("fr", "ar"):
            lines.append(
                "  <url>\n"
                f"    <loc>{canonical_url(lang, page_file)}</loc>\n"
                f"    <priority>{float(priority) - 0.1:.1f}</priority>\n"
                "  </url>"
            )
    lines.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_localized_faq_indexes():
    original = json.loads((ROOT / "faq-index.json").read_text(encoding="utf-8"))
    for lang in ("fr", "ar"):
        parser = PageParser(lang, {}, f"{lang}/faq.html", collect_only=False)
        source = (ROOT / lang / "faq.html").read_text(encoding="utf-8")
        parser.feed(source)
        structured_documents: list[dict] = []
        for match in re.finditer(r'<script type="application/ld\+json">([\s\S]*?)</script>', source):
            try:
                document = json.loads(match.group(1))
            except json.JSONDecodeError:
                continue
            if document.get("@type") == "FAQPage":
                structured_documents.append(document)
        if not structured_documents:
            raise RuntimeError(f"No localized FAQ JSON-LD found for {lang}")
        main_entity = structured_documents[0].get("mainEntity", [])
        if len(main_entity) != len(original["entries"]):
            raise RuntimeError(f"Localized FAQ JSON-LD count mismatch for {lang}")
        entries = []
        for item, original_entry in zip(main_entity, original["entries"]):
            entry_id = original_entry["id"]
            entries.append({
                "id": entry_id,
                "question": item.get("name", ""),
                "answer": item.get("acceptedAnswer", {}).get("text", ""),
                "source": f"{lang}/faq.html#{entry_id}",
                "tags": (original_entry or {}).get("tags", []),
            })
        output = {"language": lang, "entries": entries}
        (ROOT / f"faq-index-{lang}.json").write_text(
            json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def main():
    FR_DIR.mkdir(exist_ok=True)
    AR_DIR.mkdir(exist_ok=True)
    write_english_switchers()

    source_strings: set[str] = set()
    temporary_translations: dict[str, str] = {}
    for page_file, _ in PAGES:
        _, collected = parse_page(page_file, "en", temporary_translations, collect_only=True)
        source_strings.update(collected)

    caches = {lang: TranslationCache(lang) for lang in ("fr", "ar")}
    for cache in caches.values():
        cache.ensure(sorted(source_strings))

    for lang, directory in (("fr", FR_DIR), ("ar", AR_DIR)):
        directory.mkdir(exist_ok=True)
        translations = dict(caches[lang].values)
        overrides_path = SCRIPT_DIR / f"overrides-{lang}.json"
        if overrides_path.exists():
            # Hand or offline backfilled translations win over the network cache.
            translations.update(json.loads(overrides_path.read_text(encoding="utf-8")))
        for page_file, _ in PAGES:
            generated, _ = parse_page(page_file, lang, translations)
            (directory / page_file).write_text(generated, encoding="utf-8")
            print(f"  {lang}/{page_file}")

    write_localized_faq_indexes()
    write_sitemap()
    print(f"Generated {len(PAGES)} English switchers, {len(PAGES)} French pages and {len(PAGES)} Arabic pages.")


if __name__ == "__main__":
    main()
