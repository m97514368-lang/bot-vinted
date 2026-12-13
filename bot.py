import json, os, smtplib, statistics, time, urllib.parse, urllib.request
from email.message import EmailMessage
from http.cookiejar import CookieJar

# ===== TES CRITÈRES (modifie ici) =====
RECHERCHES = [
    "nike sweat", "nike veste", "nike air force",
    "ralph lauren pull", "ralph lauren chemise", "ralph lauren polo",
]
MARQUES = ["nike", "ralph lauren"]
ETATS = ["neuf avec étiquette", "neuf sans étiquette", "très bon état"]
PRIX_MAX = 30          # en euros
REMISE_MIN = 0.40      # au moins 40 % sous le prix médian
GAIN_MIN = 8           # écart minimum en euros
MOTS_INTERDITS = ["enfant", "ans", "tache", "troué", "réplique"]
# ======================================

SITE = "https://www.vinted.fr"
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
opener.addheaders = [("User-Agent", "Mozilla/5.0"), ("Accept-Language", "fr-FR")]


def chercher(texte):
    params = urllib.parse.urlencode(
        {"search_text": texte, "order": "newest_first", "per_page": 96})
    with opener.open(f"{SITE}/api/v2/catalog/items?{params}", timeout=30) as r:
        return json.load(r)["items"]


def prix(a):
    p = a["price"]
    return float(p["amount"] if isinstance(p, dict) else p)


def bon_etat(a):
    marque = (a.get("brand_title") or "").lower()
    return (any(m in marque for m in MARQUES)
            and (a.get("status") or "").lower() in ETATS)


def bonnes_affaires(annonces):
    comparables = [a for a in annonces if bon_etat(a)]
    if len(comparables) < 10:
        return []
    median = statistics.median(prix(a) for a in comparables)
    resultat = []
    for a in comparables:
        p = prix(a)
        mots = a["title"].lower().split()
        if (p <= PRIX_MAX and p <= median * (1 - REMISE_MIN)
                and median - p >= GAIN_MIN
                and not any(x in mots for x in MOTS_INTERDITS)):
            resultat.append((median - p, p, median, a))
    return resultat


def envoyer(affaires):
    msg = EmailMessage()
    msg["Subject"] = f"Vinted : {len(affaires)} bonne(s) affaire(s)"
    msg["From"] = msg["To"] = os.environ["EMAIL"]
    msg.set_content("\n\n".join(
        f"{a['title']} ({a.get('status')})\n"
        f"{p:.2f} € (médiane {med:.2f} €, écart {gain:.2f} €)\n{a['url']}"
        for gain, p, med, a in affaires))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(os.environ["EMAIL"], os.environ["MOT_DE_PASSE"])
        s.send_message(msg)


def main():
    try:
        with open("vus.json") as f:
            vus = json.load(f)
    except FileNotFoundError:
        vus = []
    opener.open(SITE, timeout=30).close()
    trouvees = {}
    for texte in RECHERCHES:
        for affaire in bonnes_affaires(chercher(texte)):
            if affaire[3]["id"] not in vus:
                trouvees[affaire[3]["id"]] = affaire
        time.sleep(5)
    if trouvees:
        envoyer(sorted(trouvees.values(), key=lambda x: x[0], reverse=True)[:15])
        vus += list(trouvees)
    with open("vus.json", "w") as f:
        json.dump(vus[-3000:], f)
    print(f"{len(trouvees)} nouvelle(s) affaire(s)")


if __name__ == "__main__":
    main()
