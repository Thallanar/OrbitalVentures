"""Onde cada imagem dos modelos fica: Intermediate/Art/Imagens/<finalidade>/<grupo>/<assunto>/.

A finalidade é `revisao` (as imagens do --review) ou `conceitos` (os estudos de silhueta). Os grupos e os assuntos são os mesmos de docs/img/. Um modelo
novo entra aqui antes da primeira imagem: um nome sem pasta dá erro, para nada ficar solto. Regras em CLAUDE.md, seção Imagens.
"""

from pathlib import Path

# o começo do nome do arquivo, depois de "review_" -> a pasta
SUBJECTS = {
    **{k: f"foguetes/{v}" for k, v in {
        "kestrel": "kestrel9", "engines": "kestrel9", "interstage": "kestrel9", "vac": "kestrel9", "hull": "kestrel9", "adapter": "kestrel9", "fairing": "kestrel9", "parts": "pecas",
        "carcara": "carcara", "tucano": "tucano", "albatroz": "albatroz", "quero": "quero-quero", "colibri": "colibri", "gaviao": "gaviao", "jaburu": "jaburu",
        "guara": "guara", "sucuri": "sucuri"}.items()},
    "jabuti": "naves/jabuti",
    "tatu": "naves/tatu",
    "lunar": "naves/quero-quero-lunar",
    "caranguejeira": "naves/caranguejeira",
    "sauva": "naves/sauva",
    "arraia": "naves/arraia",
    "capivara": "naves/capivara",
    "jacareacu": "naves/jacare-acu",        # sem o sublinhado: o assunto é o pedaço do nome até o primeiro "_"
    "teiu": "naves/teiu",
    "tamandua": "naves/tamandua",
    "mirante": "satelites/mirante1",
    "flora": "cenario/vegetacao",
    **{k: f"base/{v}" for k, v in {
        "pad": "plataforma", "launchpad": "plataforma", "hangar": "galpao", "factory": "fabrica", "teststand": "bancada-teste", "depot": "deposito", "mission": "controle",
        "research": "ped", "payload": "cargas", "tracking": "rastreio", "admin": "administracao", "support": "apoio", "solar": "energia", "wind": "energia", "museum": "museu", "runway": "pista"}.items()},
}


def folder(name):
    """A pasta de uma imagem, pelo nome do arquivo."""
    stem = Path(name).stem
    if stem == "review":
        return "revisao/foguetes/kestrel9"
    kind, _, rest = stem.partition("_")
    if kind == "conceito":
        return "conceitos/naves" if rest.startswith("nave") else "conceitos/foguetes"
    subject = rest.split("_")[0]
    if kind != "review" or subject not in SUBJECTS:
        raise ValueError(f"a imagem {name} não tem pasta: acrescente o assunto em Tools/Art/image_paths.py")
    return f"revisao/{SUBJECTS[subject]}"


def image_path(path):
    """O caminho definitivo de uma imagem que um gerador pediu em Intermediate/Art/, com a pasta já criada."""
    path = Path(path)
    out = path.parent / "Imagens" / folder(path.name) / path.name
    out.parent.mkdir(parents=True, exist_ok=True)
    return out
