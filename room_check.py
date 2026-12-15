"""Vérifie que le plan contient les pièces demandées dans la description."""
import re
import unicodedata

# Pour chaque type de pièce : les mots qui le désignent (sans accents)
CONCEPTS = {
    "salon": ["salon", "sejour", "living"],
    "cuisine": ["cuisine", "kitchen"],
    "chambre": ["chambre", "bedroom"],
    "bureau": ["bureau", "office"],
    "salle de bain": ["salle de bain", "bathroom", "douche"],
    "terrasse": ["terrasse", "terrace"],
    "garage": ["garage"],
    "couloir": ["couloir", "entree", "hallway"],
    "salle a manger": ["salle a manger", "dining"],
}

NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4,
           "one": 1, "two": 2, "three": 3, "four": 4}


def norm(text):
    """Minuscules et sans accents : 'Entrée' -> 'entree'."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def wanted(description):
    """Combien de pièces de chaque type la description demande."""
    d = norm(description)
    result = {}
    for concept, words in CONCEPTS.items():
        best = 0
        for w in words:
            for m in re.finditer(r"(?:(\d+|[a-z]+)\s+)?" + re.escape(w) + r"s?\b", d):
                token = m.group(1)
                count = int(token) if token and token.isdigit() else NUMBERS.get(token, 1)
                best = max(best, count)
        if best:
            result[concept] = best
    return result


def missing_rooms(description, plan):
    """Liste d'erreurs : pièces demandées mais absentes du plan."""
    names = [norm(r["name"]) for r in plan["rooms"]]
    errors = []
    for concept, count in wanted(description).items():
        have = sum(any(w in n for w in CONCEPTS[concept]) for n in names)
        if have < count:
            errors.append(
                f"la description demande {count} '{concept}' mais le plan en contient {have} "
                f"(le nom de la pièce doit contenir le mot '{concept}')"
            )
    return errors
