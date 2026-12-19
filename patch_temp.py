def replace(path, old, new, count=1):
    src = open(path).read()
    assert src.count(old) == count, f"{path} : {src.count(old)} occurrence(s) de {old[:40]!r}, {count} attendue(s)"
    open(path, "w").write(src.replace(old, new))

replace("generate_plan.py", "def chat(messages):", "def chat(messages, temperature=0.2):")
replace("generate_plan.py", '"options": {"temperature": 0.2},', '"options": {"temperature": temperature},')
replace("generate_plan.py",
        "def generate(description, trace=None):",
        "def temperature_for(attempt):\n"
        '    """0,2 au premier essai, puis +0,15 à chaque échec (plafonné à 0,9) pour faire explorer le modèle."""\n'
        "    return round(min(0.2 + 0.15 * (attempt - 1), 0.9), 2)\n"
        "\n\n"
        "def generate(description, trace=None):")
replace("generate_plan.py",
        "        raw = chat(messages)\n",
        "        raw = chat(messages, temperature=temperature_for(attempt))\n")

# Les faux modèles des tests doivent accepter le nouvel argument
src = open("test_api.py").read()
n = src.count("lambda messages:")
assert n > 0
src = src.replace("lambda messages:", "lambda messages, temperature=0.2:")
assert src.count("def down(messages):") == 1
src = src.replace("def down(messages):", "def down(messages, temperature=0.2):")
open("test_api.py", "w").write(src)

print("OK : température progressive ajoutée")
